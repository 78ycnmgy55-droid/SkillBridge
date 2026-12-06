from django.contrib.auth.models import Group, Permission
from rest_framework.test import APITestCase
from django.urls import reverse
from django.test import TestCase

from accounts.models import User
from bookings.models import Booking
from .models import Skill, SkillCategory, SkillOffering


class SkillAPITests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.mentor = User.objects.create_user(
            username="mentor",
            email="mentor@example.com",
            password="test-password",
            role=User.Role.MENTOR,
        )
        cls.learner = User.objects.create_user(
            username="learner",
            password="test-password",
            role=User.Role.LEARNER,
        )
        cls.category = SkillCategory.objects.create(name="Technology")
        cls.skill = Skill.objects.create(
            name="Python",
            category=cls.category,
        )

    def test_catalog_is_public(self):
        self.assertEqual(self.client.get("/api/categories/").status_code, 200)
        response = self.client.get("/api/skills/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data[0]["name"], "Python")

    def test_browsable_api_login_and_logout_routes_are_available(self):
        self.assertEqual(reverse("rest_framework:login"), "/api-auth/login/")
        self.assertEqual(reverse("rest_framework:logout"), "/api-auth/logout/")

    def test_mentor_can_create_offering_without_exposing_sensitive_user_data(self):
        self.client.force_authenticate(self.mentor)
        response = self.client.post(
            "/api/offerings/",
            {
                "skill_id": self.skill.pk,
                "description": "One-to-one Python mentoring",
                "hourly_rate": "25.00",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["mentor"]["username"], "mentor")
        self.assertNotIn("email", response.data["mentor"])
        self.assertNotIn("password", response.data["mentor"])

    def test_api_mentor_without_mentor_group_is_denied(self):
        self.mentor.groups.set([Group.objects.get(name="Learners")])
        self.client.force_authenticate(self.mentor)

        response = self.client.post(
            "/api/offerings/",
            {"skill_id": self.skill.pk, "hourly_rate": "25.00"},
            format="json",
        )

        self.assertEqual(response.status_code, 403)

    def test_learner_cannot_create_offering(self):
        self.client.force_authenticate(self.learner)
        response = self.client.post(
            "/api/offerings/",
            {"skill_id": self.skill.pk, "hourly_rate": "25.00"},
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_anonymous_user_cannot_create_offering(self):
        response = self.client.post(
            "/api/offerings/",
            {"skill_id": self.skill.pk, "hourly_rate": "25.00"},
            format="json",
        )

        self.assertIn(response.status_code, (401, 403))


class SkillBridgeWebsiteTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.mentor = User.objects.create_user(
            username="site-mentor",
            password="test-password",
            role=User.Role.MENTOR,
        )
        cls.other_mentor = User.objects.create_user(
            username="other-site-mentor",
            password="test-password",
            role=User.Role.MENTOR,
        )
        cls.learner = User.objects.create_user(
            username="site-learner",
            password="test-password",
            role=User.Role.LEARNER,
        )
        cls.category = SkillCategory.objects.create(name="Web Development")
        cls.skill = Skill.objects.create(name="Django", category=cls.category)
        cls.second_skill = Skill.objects.create(name="JavaScript", category=cls.category)
        cls.offering = SkillOffering.objects.create(
            mentor=cls.mentor,
            skill=cls.skill,
            description="Hands-on Django help.",
            hourly_rate="35.00",
        )
        cls.hidden_offering = SkillOffering.objects.create(
            mentor=cls.other_mentor,
            skill=cls.second_skill,
            description="Not currently listed.",
            hourly_rate="20.00",
            is_active=False,
        )

    def test_public_catalog_and_offering_pages_render_dynamic_content(self):
        self.assertContains(self.client.get(reverse("web-skill-list")), "Django")
        self.assertContains(self.client.get(reverse("web-skill-detail", kwargs={"pk": self.skill.pk})), "Hands-on Django help.")
        self.assertContains(self.client.get(reverse("web-category-list")), "Web Development")
        self.assertContains(self.client.get(reverse("web-offering-list")), "Django")
        self.assertContains(
            self.client.get(reverse("web-offering-detail", kwargs={"pk": self.offering.pk})),
            "35.00",
        )

    def test_inactive_offering_is_not_public(self):
        response = self.client.get(reverse("web-offering-detail", kwargs={"pk": self.hidden_offering.pk}))

        self.assertEqual(response.status_code, 404)

    def test_mentor_can_create_update_and_delete_owned_offering(self):
        self.client.force_login(self.mentor)
        create_url = reverse("web-offering-create")
        self.assertEqual(self.client.get(create_url).status_code, 200)

        response = self.client.post(create_url, {
            "skill": self.second_skill.pk,
            "description": "JavaScript mentoring sessions.",
            "hourly_rate": "40.00",
            "is_active": "on",
        })
        created = SkillOffering.objects.get(mentor=self.mentor, skill=self.second_skill)
        self.assertRedirects(response, reverse("web-offering-detail", kwargs={"pk": created.pk}))

        edit_url = reverse("web-offering-edit", kwargs={"pk": created.pk})
        self.assertEqual(self.client.get(edit_url).status_code, 200)
        response = self.client.post(edit_url, {
            "skill": self.second_skill.pk,
            "description": "Updated JavaScript mentoring.",
            "hourly_rate": "45.00",
            "is_active": "on",
        })
        self.assertRedirects(response, reverse("web-offering-detail", kwargs={"pk": created.pk}))
        created.refresh_from_db()
        self.assertEqual(created.hourly_rate, 45)

        delete_url = reverse("web-offering-delete", kwargs={"pk": created.pk})
        self.assertEqual(self.client.get(delete_url).status_code, 200)
        response = self.client.post(delete_url)
        self.assertRedirects(response, reverse("web-offering-list"))
        self.assertFalse(SkillOffering.objects.filter(pk=created.pk).exists())

    def test_only_own_offerings_can_be_changed_or_deleted(self):
        self.client.force_login(self.other_mentor)

        update_url = reverse("web-offering-edit", kwargs={"pk": self.offering.pk})
        delete_url = reverse("web-offering-delete", kwargs={"pk": self.offering.pk})
        update_response = self.client.post(update_url, {"description": "Unauthorized edit"})
        delete_response = self.client.post(delete_url)

        self.assertEqual(update_response.status_code, 404)
        self.assertEqual(delete_response.status_code, 404)
        self.assertTrue(SkillOffering.objects.filter(pk=self.offering.pk).exists())
        self.offering.refresh_from_db()
        self.assertEqual(self.offering.description, "Hands-on Django help.")

    def test_learners_cannot_create_offerings(self):
        self.client.force_login(self.learner)

        response = self.client.get(reverse("web-offering-create"))

        self.assertEqual(response.status_code, 403)

    def test_anonymous_user_is_denied_offering_creation(self):
        response = self.client.get(reverse("web-offering-create"))

        self.assertEqual(response.status_code, 403)

    def test_mentor_in_wrong_group_cannot_create_offering(self):
        self.mentor.groups.set([Group.objects.get(name="Learners")])
        self.client.force_login(self.mentor)

        response = self.client.get(reverse("web-offering-create"))

        self.assertEqual(response.status_code, 403)

    def test_mentor_group_without_add_permission_cannot_create_offering(self):
        mentor_group = Group.objects.get(name="Mentors")
        mentor_group.permissions.remove(
            Permission.objects.get(
                content_type__app_label="skills",
                codename="add_skilloffering",
            )
        )
        self.mentor.groups.set([mentor_group])
        self.client.force_login(self.mentor)

        response = self.client.get(reverse("web-offering-create"))

        self.assertEqual(response.status_code, 403)

    def test_both_role_can_create_an_offering_and_a_booking(self):
        both_user = User.objects.create_user(
            username="both-role-member",
            password="test-password",
            role=User.Role.BOTH,
        )
        self.assertSetEqual(
            set(both_user.groups.values_list("name", flat=True)),
            {"Learners", "Mentors"},
        )
        self.client.force_login(both_user)

        offering_response = self.client.post(reverse("web-offering-create"), {
            "skill": self.second_skill.pk,
            "description": "JavaScript mentoring sessions.",
            "hourly_rate": "40.00",
            "is_active": "on",
        })
        self.assertEqual(offering_response.status_code, 302)
        self.assertTrue(
            SkillOffering.objects.filter(mentor=both_user, skill=self.second_skill).exists()
        )

        booking_response = self.client.post(
            reverse("booking-create", kwargs={"offering_id": self.offering.pk}),
            {
                "offering": self.offering.pk,
                "start_time": "2026-12-10T10:00",
                "end_time": "2026-12-10T11:00",
                "message": "I would like to learn Django.",
            },
        )
        self.assertEqual(booking_response.status_code, 302)
        self.assertTrue(Booking.objects.filter(learner=both_user, offering=self.offering).exists())
