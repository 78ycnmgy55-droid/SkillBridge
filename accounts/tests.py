from io import BytesIO
import tempfile

from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.template.loader import get_template
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from skills.models import Skill, SkillCategory
from .forms import ProfileForm, RegistrationForm
from .models import User


class WebsiteAuthenticationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        category = SkillCategory.objects.create(name="Technology")
        cls.skill = Skill.objects.create(name="Python", category=category)

    def registration_data(self, username="new-learner", role=User.Role.LEARNER):
        return {
            "username": username,
            "email": f"{username}@example.com",
            "first_name": "New",
            "last_name": "Member",
            "role": role,
            "bio": "Ready to learn.",
            "location": "Sofia",
            "interested_skills": [str(self.skill.pk)],
            "password1": "Bridge-Strong!2026-Account",
            "password2": "Bridge-Strong!2026-Account",
        }

    def test_registration_assigns_learner_group_permissions_and_signs_in(self):
        response = self.client.post(reverse("register"), self.registration_data())

        self.assertRedirects(response, reverse("dashboard"))
        user = User.objects.get(username="new-learner")
        self.assertTrue(user.is_authenticated)
        self.assertEqual(list(user.groups.values_list("name", flat=True)), ["Learners"])
        self.assertTrue(user.has_perm("bookings.add_booking"))
        self.assertTrue(user.has_perm("reviews.add_review"))
        self.assertFalse(user.has_perm("skills.add_skilloffering"))
        self.assertEqual(list(user.interested_skills.all()), [self.skill])

    def test_registration_assigns_mentor_group(self):
        response = self.client.post(
            reverse("register"),
            self.registration_data(username="new-mentor", role=User.Role.MENTOR),
        )

        self.assertRedirects(response, reverse("dashboard"))
        mentor = User.objects.get(username="new-mentor")
        self.assertEqual(list(mentor.groups.values_list("name", flat=True)), ["Mentors"])
        self.assertTrue(mentor.has_perm("skills.add_skilloffering"))
        self.assertFalse(mentor.has_perm("bookings.add_booking"))
        self.assertTrue(Group.objects.filter(name="Learners").exists())
        self.assertTrue(Group.objects.filter(name="Mentors").exists())

    def test_both_role_is_assigned_to_both_groups(self):
        self.client.post(
            reverse("register"),
            self.registration_data(username="dual-member", role=User.Role.BOTH),
        )

        user = User.objects.get(username="dual-member")
        self.assertSetEqual(set(user.groups.values_list("name", flat=True)), {"Learners", "Mentors"})
        self.assertTrue(user.has_perm("bookings.add_booking"))
        self.assertTrue(user.has_perm("skills.add_skilloffering"))
        self.assertTrue(user.has_perm("reviews.add_review"))

    def test_role_changes_synchronize_groups_for_existing_users(self):
        user = User.objects.create_user(
            username="role-change-member",
            password="test-password",
            role=User.Role.MENTOR,
        )
        self.assertSetEqual(
            set(user.groups.values_list("name", flat=True)),
            {"Mentors"},
        )

        user.role = User.Role.BOTH
        user.save(update_fields=("role",))
        user.refresh_from_db()

        self.assertSetEqual(
            set(user.groups.values_list("name", flat=True)),
            {"Learners", "Mentors"},
        )
        self.assertTrue(user.has_perm("bookings.add_booking"))
        self.assertTrue(user.has_perm("skills.add_skilloffering"))

    def test_registration_rejects_mismatched_passwords_with_friendly_error(self):
        data = self.registration_data()
        data["password2"] = "Different-Password!2026"

        response = self.client.post(reverse("register"), data)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "The passwords do not match")
        self.assertFalse(User.objects.filter(username="new-learner").exists())

    def test_login_and_post_logout_work(self):
        user = User.objects.create_user(username="member", password="Bridge-Strong!2026-Account")

        response = self.client.post(reverse("login"), {
            "username": user.username,
            "password": "Bridge-Strong!2026-Account",
        })
        self.assertRedirects(response, reverse("dashboard"))
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 200)

        response = self.client.post(reverse("logout"))
        self.assertRedirects(response, reverse("home"))
        self.assertRedirects(self.client.get(reverse("dashboard")), f"{reverse('login')}?next={reverse('dashboard')}")

    def test_private_dashboard_redirects_anonymous_user_to_login(self):
        response = self.client.get(reverse("dashboard"))

        self.assertRedirects(response, f"{reverse('login')}?next={reverse('dashboard')}")

    def test_public_home_and_mentor_pages_render_database_content(self):
        mentor = User.objects.create_user(
            username="profile-mentor",
            password="test-password",
            role=User.Role.MENTOR,
            bio="I teach Python.",
        )

        home = self.client.get(reverse("home"))
        directory = self.client.get(reverse("mentor-list"))
        profile = self.client.get(reverse("mentor-detail", kwargs={"username": mentor.username}))

        self.assertContains(home, "Technology")
        self.assertContains(directory, "profile-mentor")
        self.assertContains(profile, "I teach Python.")

    def test_profile_form_disables_username_and_excludes_sensitive_fields(self):
        user = User.objects.create_user(username="profile-owner", password="test-password")
        form = ProfileForm(instance=user)

        self.assertTrue(form.fields["username"].disabled)
        self.assertNotIn("password", form.fields)
        self.assertNotIn("role", form.fields)
        self.assertEqual(form.fields["bio"].widget.attrs["placeholder"], "A little about you")

    def test_profile_page_updates_only_the_signed_in_users_editable_fields(self):
        user = User.objects.create_user(
            username="profile-page-owner",
            password="test-password",
            role=User.Role.LEARNER,
        )
        self.client.force_login(user)
        profile_url = reverse("profile-edit")

        self.assertEqual(self.client.get(profile_url).status_code, 200)
        response = self.client.post(profile_url, {
            "username": "attempted-rename",
            "first_name": "Updated",
            "last_name": "Member",
            "email": "updated@example.com",
            "bio": "Updated introduction.",
            "location": "Sofia",
            "role": User.Role.MENTOR,
        })

        self.assertRedirects(response, reverse("dashboard"))
        user.refresh_from_db()
        self.assertEqual(user.username, "profile-page-owner")
        self.assertEqual(user.role, User.Role.LEARNER)
        self.assertEqual(user.bio, "Updated introduction.")

    def profile_update_data(self, profile_image=None):
        data = {
            "first_name": "Profile",
            "last_name": "Member",
            "email": "profile@example.com",
            "bio": "A profile for image upload tests.",
            "location": "Sofia",
            "interested_skills": [],
        }
        if profile_image is not None:
            data["profile_image"] = profile_image
        return data

    def make_image_upload(self, image_format="PNG", name="avatar.png", padding=b""):
        output = BytesIO()
        Image.new("RGB", (20, 20), color="blue").save(output, format=image_format)
        return SimpleUploadedFile(
            name,
            output.getvalue() + padding,
            content_type=f"image/{image_format.lower()}",
        )

    def test_profile_image_upload_is_saved_and_displayed(self):
        media_directory = tempfile.TemporaryDirectory()
        self.addCleanup(media_directory.cleanup)
        with override_settings(MEDIA_ROOT=media_directory.name):
            user = User.objects.create_user(
                username="image-mentor",
                password="test-password",
                role=User.Role.MENTOR,
            )
            self.client.force_login(user)

            response = self.client.post(
                reverse("profile-edit"),
                self.profile_update_data(self.make_image_upload()),
            )

            self.assertRedirects(response, reverse("dashboard"))
            user.refresh_from_db()
            self.assertTrue(user.profile_image.name.startswith(f"profile_images/{user.pk}/"))
            self.assertTrue(user.profile_image.name.endswith(".png"))
            self.assertTrue(user.profile_image.storage.exists(user.profile_image.name))
            profile_response = self.client.get(
                reverse("mentor-detail", kwargs={"username": user.username})
            )
            self.assertContains(profile_response, user.profile_image.url)

    def test_profile_image_upload_rejects_unsupported_format(self):
        user = User.objects.create_user(username="gif-member", password="test-password")
        self.client.force_login(user)

        response = self.client.post(
            reverse("profile-edit"),
            self.profile_update_data(self.make_image_upload("GIF", "avatar.gif")),
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Profile images must be PNG, JPEG, or WebP files.")
        user.refresh_from_db()
        self.assertFalse(user.profile_image)

    def test_profile_image_upload_rejects_invalid_image_content(self):
        user = User.objects.create_user(username="invalid-image-member", password="test-password")
        self.client.force_login(user)
        invalid_image = SimpleUploadedFile(
            "not-an-image.png",
            b"not an image",
            content_type="image/png",
        )

        response = self.client.post(
            reverse("profile-edit"),
            self.profile_update_data(invalid_image),
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Please upload a valid PNG, JPEG, or WebP image.")
        user.refresh_from_db()
        self.assertFalse(user.profile_image)

    def test_profile_image_upload_rejects_files_over_five_megabytes(self):
        user = User.objects.create_user(username="large-image-member", password="test-password")
        self.client.force_login(user)
        oversized_image = self.make_image_upload(padding=b"0" * (5 * 1024 * 1024 + 1))

        response = self.client.post(
            reverse("profile-edit"),
            self.profile_update_data(oversized_image),
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Profile images must be 5 MB or smaller.")
        user.refresh_from_db()
        self.assertFalse(user.profile_image)

    def test_missing_profile_image_uses_initial_fallback(self):
        user = User.objects.create_user(username="fallback-member", password="test-password")
        self.client.force_login(user)

        response = self.client.get(reverse("dashboard"))

        self.assertContains(response, 'aria-label="No profile image uploaded"')
        self.assertContains(response, ">F</div>")

    def test_registration_form_has_styled_fields_and_help_text(self):
        form = RegistrationForm()

        self.assertIn("Choose a username", form.fields["username"].widget.attrs["placeholder"])
        self.assertTrue(form.fields["role"].help_text)
        self.assertTrue(form.fields["password1"].help_text)

    def test_role_dashboards_and_custom_error_pages_render(self):
        learner = User.objects.create_user(
            username="dashboard-learner",
            password="test-password",
            role=User.Role.LEARNER,
        )
        mentor = User.objects.create_user(
            username="dashboard-mentor",
            password="test-password",
            role=User.Role.MENTOR,
        )

        self.client.force_login(learner)
        self.assertEqual(self.client.get(reverse("learner-dashboard")).status_code, 200)
        self.assertEqual(self.client.get(reverse("mentor-dashboard")).status_code, 403)
        self.client.force_login(mentor)
        self.assertEqual(self.client.get(reverse("mentor-dashboard")).status_code, 200)
        self.assertEqual(self.client.get(reverse("learner-dashboard")).status_code, 403)

        self.assertIsNotNone(get_template("500.html"))
        with override_settings(DEBUG=False):
            not_found = self.client.get("/this-page-does-not-exist/")
        self.assertEqual(not_found.status_code, 404)
        self.assertContains(not_found, "We couldn't find that page", status_code=404)
