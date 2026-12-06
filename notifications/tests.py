from rest_framework.test import APITestCase
from django.db.utils import OperationalError
from django.test import TestCase
from django.urls import reverse
from unittest.mock import patch

from accounts.models import User
from bookings.models import Booking
from notifications.services import schedule_booking_notification
from notifications.tasks import create_booking_notification_task
from skills.models import Skill, SkillCategory, SkillOffering
from .models import Notification


class NotificationAPITests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.recipient = User.objects.create_user(
            username="recipient",
            password="test-password",
        )
        cls.other_user = User.objects.create_user(
            username="other-user",
            password="test-password",
        )
        cls.own_notification = Notification.objects.create(
            recipient=cls.recipient,
            title="Booking update",
            message="Your booking was updated.",
        )
        cls.other_notification = Notification.objects.create(
            recipient=cls.other_user,
            title="Private update",
            message="This belongs to another user.",
        )

    def test_user_lists_only_their_notifications(self):
        self.client.force_authenticate(self.recipient)

        response = self.client.get("/api/notifications/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["id"] for item in response.data], [self.own_notification.pk])

    def test_user_can_mark_own_notification_read(self):
        self.client.force_authenticate(self.recipient)

        response = self.client.post(
            f"/api/notifications/{self.own_notification.pk}/read/"
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["is_read"])
        self.own_notification.refresh_from_db()
        self.assertTrue(self.own_notification.is_read)

    def test_user_cannot_mark_another_users_notification_read(self):
        self.client.force_authenticate(self.recipient)

        response = self.client.post(
            f"/api/notifications/{self.other_notification.pk}/read/"
        )

        self.assertEqual(response.status_code, 404)
        self.other_notification.refresh_from_db()
        self.assertFalse(self.other_notification.is_read)


class BookingNotificationTaskTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.mentor = User.objects.create_user(
            username="task-mentor",
            password="test-password",
            role=User.Role.MENTOR,
        )
        cls.learner = User.objects.create_user(
            username="task-learner",
            password="test-password",
            role=User.Role.LEARNER,
        )
        category = SkillCategory.objects.create(name="Task Skills")
        skill = Skill.objects.create(name="Celery", category=category)
        offering = SkillOffering.objects.create(
            mentor=cls.mentor,
            skill=skill,
            hourly_rate="20.00",
        )
        cls.booking = Booking.objects.create(
            learner=cls.learner,
            offering=offering,
            start_time="2026-12-10T10:00:00Z",
            end_time="2026-12-10T11:00:00Z",
        )

    def test_task_creates_the_expected_notification_once(self):
        first_result = create_booking_notification_task.apply(
            args=(self.booking.pk, Booking.Status.PENDING),
            throw=True,
        )
        repeated_result = create_booking_notification_task.apply(
            args=(self.booking.pk, Booking.Status.PENDING),
            throw=True,
        )

        self.assertEqual(first_result.get(), repeated_result.get())
        self.assertEqual(Notification.objects.count(), 1)
        notification = Notification.objects.get()
        self.assertEqual(notification.recipient, self.mentor)
        self.assertEqual(notification.title, "Booking requested")
        self.assertEqual(notification.message, "task-learner requested a session for Celery.")
        self.assertEqual(notification.event_key, f"booking:{self.booking.pk}:PENDING")

    def test_scheduler_falls_back_to_sync_when_redis_submission_fails(self):
        with patch.object(
            create_booking_notification_task,
            "apply_async",
            side_effect=OperationalError("Redis unavailable"),
        ):
            with self.assertLogs("notifications.services", level="ERROR"):
                with self.captureOnCommitCallbacks(execute=True):
                    schedule_booking_notification(self.booking)

        notification = Notification.objects.get()
        self.assertEqual(notification.recipient, self.mentor)
        self.assertEqual(notification.title, "Booking requested")


class NotificationWebsiteTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.recipient = User.objects.create_user(username="web-recipient", password="test-password")
        cls.other_user = User.objects.create_user(username="web-other-recipient", password="test-password")
        cls.own_notification = Notification.objects.create(
            recipient=cls.recipient,
            title="Booking update",
            message="Your booking was accepted.",
        )
        cls.other_notification = Notification.objects.create(
            recipient=cls.other_user,
            title="Private update",
            message="This notification belongs to someone else.",
        )

    def test_notification_page_is_private_and_mark_read_is_owner_scoped(self):
        self.assertRedirects(
            self.client.get(reverse("web-notification-list")),
            f"{reverse('login')}?next={reverse('web-notification-list')}",
        )
        self.client.force_login(self.recipient)

        listing = self.client.get(reverse("web-notification-list"))
        self.assertContains(listing, "Your booking was accepted.")
        self.assertNotContains(listing, "This notification belongs to someone else.")

        own_url = reverse("web-notification-mark-read", kwargs={"pk": self.own_notification.pk})
        self.assertRedirects(self.client.post(own_url), reverse("web-notification-list"))
        self.own_notification.refresh_from_db()
        self.assertTrue(self.own_notification.is_read)

        other_url = reverse("web-notification-mark-read", kwargs={"pk": self.other_notification.pk})
        self.assertEqual(self.client.post(other_url).status_code, 404)
        self.other_notification.refresh_from_db()
        self.assertFalse(self.other_notification.is_read)
