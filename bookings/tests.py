from rest_framework.test import APITestCase
from django.contrib.auth.models import Permission
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import User
from notifications.models import Notification
from skills.models import Skill, SkillCategory, SkillOffering
from .models import Booking


class CommittedNotificationTestMixin:
    def setUp(self):
        super().setUp()
        self._client_post = self.client.post
        self.client.post = self.post_and_run_committed_callbacks

    def post_and_run_committed_callbacks(self, *args, **kwargs):
        with self.captureOnCommitCallbacks(execute=True):
            return self._client_post(*args, **kwargs)


@override_settings(CELERY_TASK_ALWAYS_EAGER=True, CELERY_TASK_EAGER_PROPAGATES=True)
class BookingAPITests(CommittedNotificationTestMixin, APITestCase):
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
        cls.other_learner = User.objects.create_user(
            username="other-learner",
            password="test-password",
            role=User.Role.LEARNER,
        )
        cls.other_mentor = User.objects.create_user(
            username="other-mentor",
            password="test-password",
            role=User.Role.MENTOR,
        )
        cls.category = SkillCategory.objects.create(name="Technology")
        cls.skill = Skill.objects.create(name="Python", category=cls.category)
        cls.offering = SkillOffering.objects.create(
            mentor=cls.mentor,
            skill=cls.skill,
            hourly_rate="25.00",
        )

    def booking_payload(self, offering=None):
        return {
            "offering_id": (offering or self.offering).pk,
            "start_time": "2026-12-10T10:00:00Z",
            "end_time": "2026-12-10T11:00:00Z",
            "message": "I would like to learn Python.",
        }

    def test_anonymous_user_cannot_create_booking(self):
        response = self.client.post(
            "/api/bookings/",
            self.booking_payload(),
            format="json",
        )

        self.assertIn(response.status_code, (401, 403))

    def test_learner_can_create_booking_and_status_is_server_controlled(self):
        self.client.force_authenticate(self.learner)
        payload = self.booking_payload()
        payload["status"] = Booking.Status.ACCEPTED
        response = self.client.post("/api/bookings/", payload, format="json")

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["status"], Booking.Status.PENDING)
        self.assertEqual(response.data["learner"]["username"], "learner")
        self.assertNotIn("email", response.data["learner"])
        self.assertNotIn("password", response.data["learner"])
        notification = Notification.objects.get()
        self.assertEqual(notification.recipient, self.mentor)
        self.assertEqual(notification.title, "Booking requested")

    def test_booking_list_only_contains_bookings_involving_user(self):
        own_booking = Booking.objects.create(
            learner=self.learner,
            offering=self.offering,
            start_time="2026-12-10T10:00:00Z",
            end_time="2026-12-10T11:00:00Z",
        )
        Booking.objects.create(
            learner=self.other_learner,
            offering=self.offering,
            start_time="2026-12-11T10:00:00Z",
            end_time="2026-12-11T11:00:00Z",
        )
        self.client.force_authenticate(self.learner)

        response = self.client.get("/api/bookings/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["id"] for item in response.data], [own_booking.pk])

    def test_mentor_can_accept_pending_booking_only(self):
        booking = Booking.objects.create(
            learner=self.learner,
            offering=self.offering,
            start_time="2026-12-10T10:00:00Z",
            end_time="2026-12-10T11:00:00Z",
        )
        self.client.force_authenticate(self.mentor)

        response = self.client.post(f"/api/bookings/{booking.pk}/accept/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], Booking.Status.ACCEPTED)
        notification = Notification.objects.get()
        self.assertEqual(notification.recipient, self.learner)
        self.assertEqual(notification.title, "Booking accepted")

        response = self.client.post(f"/api/bookings/{booking.pk}/accept/")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Notification.objects.count(), 1)

    def test_mentor_can_reject_and_learner_can_cancel_accepted_booking(self):
        rejected_booking = Booking.objects.create(
            learner=self.learner,
            offering=self.offering,
            start_time="2026-12-10T10:00:00Z",
            end_time="2026-12-10T11:00:00Z",
        )
        self.client.force_authenticate(self.mentor)

        response = self.client.post(
            f"/api/bookings/{rejected_booking.pk}/reject/"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], Booking.Status.REJECTED)
        self.assertEqual(
            Notification.objects.get().recipient,
            self.learner,
        )
        self.assertEqual(Notification.objects.get().title, "Booking rejected")

        accepted_booking = Booking.objects.create(
            learner=self.learner,
            offering=self.offering,
            start_time="2026-12-11T10:00:00Z",
            end_time="2026-12-11T11:00:00Z",
        )
        response = self.client.post(
            f"/api/bookings/{accepted_booking.pk}/accept/"
        )
        self.assertEqual(response.status_code, 200)

        self.client.force_authenticate(self.learner)
        response = self.client.post(
            f"/api/bookings/{accepted_booking.pk}/cancel/"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], Booking.Status.CANCELLED)
        self.assertEqual(
            Notification.objects.filter(recipient=self.mentor).count(),
            1,
        )

    def test_owner_mentor_can_complete_accepted_booking_and_notify_learner(self):
        booking = Booking.objects.create(
            learner=self.learner,
            offering=self.offering,
            start_time="2026-12-10T10:00:00Z",
            end_time="2026-12-10T11:00:00Z",
            status=Booking.Status.ACCEPTED,
        )
        self.client.force_authenticate(self.mentor)

        response = self.client.post(f"/api/bookings/{booking.pk}/complete/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], Booking.Status.COMPLETED)
        notification = Notification.objects.get()
        self.assertEqual(notification.recipient, self.learner)
        self.assertEqual(notification.title, "Booking completed")

        response = self.client.post(f"/api/bookings/{booking.pk}/complete/")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Notification.objects.count(), 1)

    def test_completion_requires_accepted_booking(self):
        booking = Booking.objects.create(
            learner=self.learner,
            offering=self.offering,
            start_time="2026-12-10T10:00:00Z",
            end_time="2026-12-10T11:00:00Z",
        )
        self.client.force_authenticate(self.mentor)

        response = self.client.post(f"/api/bookings/{booking.pk}/complete/")

        self.assertEqual(response.status_code, 400)
        self.assertEqual(booking.status, Booking.Status.PENDING)
        self.assertFalse(Notification.objects.exists())

    def test_booking_actions_reject_unauthorized_participants(self):
        pending_booking = Booking.objects.create(
            learner=self.learner,
            offering=self.offering,
            start_time="2026-12-10T10:00:00Z",
            end_time="2026-12-10T11:00:00Z",
        )
        accepted_booking = Booking.objects.create(
            learner=self.learner,
            offering=self.offering,
            start_time="2026-12-11T10:00:00Z",
            end_time="2026-12-11T11:00:00Z",
            status=Booking.Status.ACCEPTED,
        )
        unauthorized_actions = (
            (self.other_mentor, pending_booking, "accept", 404),
            (self.learner, pending_booking, "reject", 403),
            (self.other_learner, accepted_booking, "cancel", 404),
            (self.other_mentor, accepted_booking, "complete", 404),
            (self.mentor, accepted_booking, "cancel", 403),
        )

        for user, booking, action, expected_status in unauthorized_actions:
            with self.subTest(user=user.username, action=action):
                self.client.force_authenticate(user)
                response = self.client.post(
                    f"/api/bookings/{booking.pk}/{action}/"
                )
                self.assertEqual(response.status_code, expected_status)

    def test_learner_cannot_book_own_offering(self):
        self.learner.role = User.Role.BOTH
        self.learner.save(update_fields=("role",))
        own_offering = SkillOffering.objects.create(
            mentor=self.learner,
            skill=self.skill,
            hourly_rate="20.00",
        )
        self.client.force_authenticate(self.learner)

        response = self.client.post(
            "/api/bookings/",
            self.booking_payload(own_offering),
            format="json",
        )

        self.assertEqual(response.status_code, 400)


@override_settings(CELERY_TASK_ALWAYS_EAGER=True, CELERY_TASK_EAGER_PROPAGATES=True)
class BookingWebsiteTests(CommittedNotificationTestMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.mentor = User.objects.create_user(
            username="web-mentor",
            password="test-password",
            role=User.Role.MENTOR,
        )
        cls.learner = User.objects.create_user(
            username="web-learner",
            password="test-password",
            role=User.Role.LEARNER,
        )
        cls.other_learner = User.objects.create_user(
            username="web-other-learner",
            password="test-password",
            role=User.Role.LEARNER,
        )
        cls.other_mentor = User.objects.create_user(
            username="web-other-mentor",
            password="test-password",
            role=User.Role.MENTOR,
        )
        category = SkillCategory.objects.create(name="Web Skills")
        skill = Skill.objects.create(name="Django Web", category=category)
        cls.offering = SkillOffering.objects.create(
            mentor=cls.mentor,
            skill=skill,
            hourly_rate="30.00",
        )

    def booking_data(self):
        return {
            "offering": self.offering.pk,
            "start_time": "2026-12-10T10:00",
            "end_time": "2026-12-10T11:00",
            "message": "I would like to build a Django app.",
        }

    def test_anonymous_user_is_denied_booking_creation(self):
        response = self.client.get(
            reverse("booking-create", kwargs={"offering_id": self.offering.pk})
        )

        self.assertEqual(response.status_code, 403)

    def test_learner_can_create_update_and_delete_pending_booking(self):
        self.client.force_login(self.learner)
        create_url = reverse("booking-create", kwargs={"offering_id": self.offering.pk})
        self.assertEqual(self.client.get(create_url).status_code, 200)

        response = self.client.post(create_url, self.booking_data())
        booking = Booking.objects.get(learner=self.learner, offering=self.offering)
        self.assertEqual(booking.status, Booking.Status.PENDING)
        self.assertRedirects(response, reverse("booking-detail", kwargs={"pk": booking.pk}))
        notification = Notification.objects.get(recipient=self.mentor)
        self.assertEqual(notification.title, "Booking requested")

        edit_url = reverse("booking-edit", kwargs={"pk": booking.pk})
        self.assertEqual(self.client.get(edit_url).status_code, 200)
        response = self.client.post(edit_url, {
            "start_time": "2026-12-11T10:00",
            "end_time": "2026-12-11T11:00",
            "message": "Updated learning goals.",
        })
        self.assertRedirects(response, reverse("booking-detail", kwargs={"pk": booking.pk}))
        booking.refresh_from_db()
        self.assertEqual(booking.message, "Updated learning goals.")

        delete_url = reverse("booking-delete", kwargs={"pk": booking.pk})
        self.assertEqual(self.client.get(delete_url).status_code, 200)
        self.assertRedirects(self.client.post(delete_url), reverse("web-booking-list"))
        self.assertFalse(Booking.objects.filter(pk=booking.pk).exists())

    def test_booking_pages_show_only_participant_bookings(self):
        own_booking = Booking.objects.create(
            learner=self.learner,
            offering=self.offering,
            start_time="2026-12-10T10:00:00Z",
            end_time="2026-12-10T11:00:00Z",
        )
        other_booking = Booking.objects.create(
            learner=self.other_learner,
            offering=self.offering,
            start_time="2026-12-11T10:00:00Z",
            end_time="2026-12-11T11:00:00Z",
        )
        self.client.force_login(self.learner)

        listing = self.client.get(reverse("web-booking-list"))
        own_detail = self.client.get(reverse("booking-detail", kwargs={"pk": own_booking.pk}))
        private_detail = self.client.get(reverse("booking-detail", kwargs={"pk": other_booking.pk}))
        edit_response = self.client.post(
            reverse("booking-edit", kwargs={"pk": other_booking.pk}),
            self.booking_data(),
        )
        delete_response = self.client.post(
            reverse("booking-delete", kwargs={"pk": other_booking.pk})
        )

        self.assertContains(listing, f"{own_booking.pk}")
        self.assertNotContains(listing, self.other_learner.username)
        self.assertEqual(list(listing.context["bookings"].values_list("pk", flat=True)), [own_booking.pk])
        self.assertEqual(own_detail.status_code, 200)
        self.assertEqual(private_detail.status_code, 404)
        self.assertEqual(edit_response.status_code, 404)
        self.assertEqual(delete_response.status_code, 404)
        self.assertTrue(Booking.objects.filter(pk=other_booking.pk).exists())

    def test_only_the_owning_mentor_can_accept_and_complete_booking(self):
        booking = Booking.objects.create(
            learner=self.learner,
            offering=self.offering,
            start_time="2026-12-10T10:00:00Z",
            end_time="2026-12-10T11:00:00Z",
        )
        self.client.force_login(self.other_mentor)
        action_url = reverse("booking-action", kwargs={"pk": booking.pk, "action": "accept"})
        self.assertEqual(self.client.post(action_url).status_code, 404)

        self.client.force_login(self.mentor)
        response = self.client.post(action_url)
        self.assertRedirects(response, reverse("booking-detail", kwargs={"pk": booking.pk}))
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.ACCEPTED)
        self.assertEqual(Notification.objects.get(recipient=self.learner).title, "Booking accepted")

        complete_url = reverse("booking-action", kwargs={"pk": booking.pk, "action": "complete"})
        response = self.client.post(complete_url)
        self.assertRedirects(response, reverse("booking-detail", kwargs={"pk": booking.pk}))
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.COMPLETED)

    def test_learner_can_cancel_but_cannot_manage_another_learners_booking(self):
        booking = Booking.objects.create(
            learner=self.learner,
            offering=self.offering,
            start_time="2026-12-10T10:00:00Z",
            end_time="2026-12-10T11:00:00Z",
            status=Booking.Status.ACCEPTED,
        )
        self.client.force_login(self.other_learner)
        cancel_url = reverse("booking-action", kwargs={"pk": booking.pk, "action": "cancel"})
        self.assertEqual(self.client.post(cancel_url).status_code, 404)

        self.client.force_login(self.mentor)
        self.assertEqual(self.client.post(cancel_url).status_code, 403)

        self.client.force_login(self.learner)
        response = self.client.post(cancel_url)
        self.assertRedirects(response, reverse("booking-detail", kwargs={"pk": booking.pk}))
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.CANCELLED)

    def test_learner_group_without_add_permission_cannot_create_booking(self):
        learner_group = self.learner.groups.get(name="Learners")
        learner_group.permissions.remove(
            Permission.objects.get(
                content_type__app_label="bookings",
                codename="add_booking",
            )
        )
        self.client.force_login(self.learner)

        response = self.client.post(
            reverse("booking-create", kwargs={"offering_id": self.offering.pk}),
            self.booking_data(),
        )

        self.assertEqual(response.status_code, 403)
        self.assertFalse(Booking.objects.filter(learner=self.learner).exists())

    def test_booking_form_rejects_reversed_times_and_does_not_offer_own_sessions(self):
        self.client.force_login(self.learner)
        response = self.client.post(
            reverse("booking-create", kwargs={"offering_id": self.offering.pk}),
            {
                "offering": self.offering.pk,
                "start_time": "2026-12-10T11:00",
                "end_time": "2026-12-10T10:00",
                "message": "Invalid timing",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "The session end must be later than its start.")

        own_offering = SkillOffering.objects.create(
            mentor=self.learner,
            skill=Skill.objects.create(name="Learner skill", category=self.offering.skill.category),
            hourly_rate="10.00",
        )
        self.assertEqual(
            self.client.get(reverse("booking-create", kwargs={"offering_id": own_offering.pk})).status_code,
            404,
        )
