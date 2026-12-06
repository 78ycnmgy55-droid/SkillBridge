from rest_framework.test import APITestCase
from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from bookings.models import Booking
from skills.models import Skill, SkillCategory, SkillOffering
from .models import Review


class ReviewAPITests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.mentor = User.objects.create_user(
            username="mentor",
            password="test-password",
            role=User.Role.MENTOR,
        )
        cls.other_mentor = User.objects.create_user(
            username="other-mentor",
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
        cls.outsider = User.objects.create_user(
            username="outsider",
            password="test-password",
        )
        category = SkillCategory.objects.create(name="Technology")
        skill = Skill.objects.create(name="Python", category=category)
        cls.offering = SkillOffering.objects.create(
            mentor=cls.mentor,
            skill=skill,
            hourly_rate="25.00",
        )
        cls.other_offering = SkillOffering.objects.create(
            mentor=cls.other_mentor,
            skill=Skill.objects.create(name="Django", category=category),
            hourly_rate="30.00",
        )
        cls.completed_booking = Booking.objects.create(
            learner=cls.learner,
            offering=cls.offering,
            start_time="2026-12-10T10:00:00Z",
            end_time="2026-12-10T11:00:00Z",
            status=Booking.Status.COMPLETED,
        )
        cls.pending_booking = Booking.objects.create(
            learner=cls.learner,
            offering=cls.offering,
            start_time="2026-12-11T10:00:00Z",
            end_time="2026-12-11T11:00:00Z",
        )
        cls.unrelated_booking = Booking.objects.create(
            learner=cls.other_learner,
            offering=cls.other_offering,
            start_time="2026-12-12T10:00:00Z",
            end_time="2026-12-12T11:00:00Z",
            status=Booking.Status.COMPLETED,
        )

    def review_payload(self, booking=None):
        return {
            "booking_id": (booking or self.completed_booking).pk,
            "rating": 5,
            "comment": "Great session.",
        }

    def test_learner_can_review_completed_booking(self):
        self.client.force_authenticate(self.learner)

        response = self.client.post(
            "/api/reviews/",
            self.review_payload(),
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["booking"], self.completed_booking.pk)
        self.assertEqual(response.data["reviewer"]["username"], "learner")
        self.assertNotIn("email", response.data["reviewer"])
        self.assertNotIn("password", response.data["reviewer"])

    def test_only_booking_learner_can_review_and_mentor_cannot_review_own_session(self):
        self.client.force_authenticate(self.other_learner)
        response = self.client.post(
            "/api/reviews/",
            self.review_payload(),
            format="json",
        )
        self.assertEqual(response.status_code, 400)

        self.client.force_authenticate(self.mentor)
        response = self.client.post(
            "/api/reviews/",
            self.review_payload(),
            format="json",
        )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Review.objects.exists())

    def test_pending_booking_cannot_be_reviewed(self):
        self.client.force_authenticate(self.learner)

        response = self.client.post(
            "/api/reviews/",
            self.review_payload(self.pending_booking),
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(Review.objects.exists())

    def test_duplicate_review_is_rejected(self):
        self.client.force_authenticate(self.learner)
        payload = self.review_payload()

        first_response = self.client.post(
            "/api/reviews/",
            payload,
            format="json",
        )
        second_response = self.client.post(
            "/api/reviews/",
            payload,
            format="json",
        )

        self.assertEqual(first_response.status_code, 201)
        self.assertEqual(second_response.status_code, 400)
        self.assertEqual(Review.objects.filter(booking=self.completed_booking).count(), 1)

    def test_review_list_is_limited_to_booking_participants(self):
        own_review = Review.objects.create(
            booking=self.completed_booking,
            reviewer=self.learner,
            rating=5,
        )
        Review.objects.create(
            booking=self.unrelated_booking,
            reviewer=self.other_learner,
            rating=4,
        )

        for participant in (self.learner, self.mentor):
            self.client.force_authenticate(participant)
            response = self.client.get("/api/reviews/")
            self.assertEqual(response.status_code, 200)
            self.assertEqual([item["id"] for item in response.data], [own_review.pk])

        self.client.force_authenticate(self.outsider)
        response = self.client.get("/api/reviews/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, [])


class ReviewWebsiteTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.mentor = User.objects.create_user(
            username="review-site-mentor",
            password="test-password",
            role=User.Role.MENTOR,
        )
        cls.learner = User.objects.create_user(
            username="review-site-learner",
            password="test-password",
            role=User.Role.LEARNER,
        )
        cls.other_learner = User.objects.create_user(
            username="review-site-other",
            password="test-password",
            role=User.Role.LEARNER,
        )
        category = SkillCategory.objects.create(name="Review Skills")
        skill = Skill.objects.create(name="Django Review", category=category)
        offering = SkillOffering.objects.create(
            mentor=cls.mentor,
            skill=skill,
            hourly_rate="25.00",
        )
        cls.completed_booking = Booking.objects.create(
            learner=cls.learner,
            offering=offering,
            start_time="2026-12-10T10:00:00Z",
            end_time="2026-12-10T11:00:00Z",
            status=Booking.Status.COMPLETED,
        )
        cls.pending_booking = Booking.objects.create(
            learner=cls.learner,
            offering=offering,
            start_time="2026-12-11T10:00:00Z",
            end_time="2026-12-11T11:00:00Z",
        )

    def test_learner_can_create_read_update_and_delete_own_review(self):
        self.client.force_login(self.learner)
        create_url = reverse("web-review-create")
        self.assertEqual(self.client.get(create_url).status_code, 200)
        response = self.client.post(create_url, {
            "booking": self.completed_booking.pk,
            "rating": 5,
            "comment": "Clear and helpful session.",
        })
        review = Review.objects.get(booking=self.completed_booking)
        self.assertEqual(review.reviewer, self.learner)
        self.assertRedirects(response, reverse("web-review-list"))
        self.assertContains(self.client.get(reverse("web-review-list")), "Django Review")
        self.assertEqual(self.client.get(reverse("web-review-detail", kwargs={"pk": review.pk})).status_code, 200)

        duplicate_response = self.client.post(create_url, {
            "booking": self.completed_booking.pk,
            "rating": 5,
            "comment": "A duplicate review.",
        })
        self.assertEqual(duplicate_response.status_code, 200)
        self.assertEqual(Review.objects.filter(booking=self.completed_booking).count(), 1)

        edit_url = reverse("web-review-edit", kwargs={"pk": review.pk})
        response = self.client.post(edit_url, {
            "booking": self.completed_booking.pk,
            "rating": 4,
            "comment": "Updated feedback.",
        })
        self.assertRedirects(response, reverse("web-review-detail", kwargs={"pk": review.pk}))
        review.refresh_from_db()
        self.assertEqual(review.rating, 4)

        delete_url = reverse("web-review-delete", kwargs={"pk": review.pk})
        self.assertEqual(self.client.get(delete_url).status_code, 200)
        self.assertRedirects(self.client.post(delete_url), reverse("web-review-list"))
        self.assertFalse(Review.objects.filter(pk=review.pk).exists())

    def test_review_form_rejects_pending_or_another_learners_booking(self):
        self.client.force_login(self.learner)
        create_url = reverse("web-review-create")

        pending_response = self.client.post(create_url, {
            "booking": self.pending_booking.pk,
            "rating": 5,
            "comment": "Not eligible yet.",
        })
        self.assertEqual(pending_response.status_code, 200)
        self.assertFalse(Review.objects.exists())

        other_booking = Booking.objects.create(
            learner=self.other_learner,
            offering=self.completed_booking.offering,
            start_time="2026-12-12T10:00:00Z",
            end_time="2026-12-12T11:00:00Z",
            status=Booking.Status.COMPLETED,
        )
        other_response = self.client.post(create_url, {
            "booking": other_booking.pk,
            "rating": 5,
            "comment": "Not your session.",
        })
        self.assertEqual(other_response.status_code, 200)
        self.assertFalse(Review.objects.exists())

    def test_review_actions_and_details_are_owner_protected(self):
        review = Review.objects.create(
            booking=self.completed_booking,
            reviewer=self.learner,
            rating=5,
            comment="Great session.",
        )
        self.client.force_login(self.other_learner)

        self.assertEqual(self.client.get(reverse("web-review-detail", kwargs={"pk": review.pk})).status_code, 404)
        self.assertEqual(self.client.get(reverse("web-review-edit", kwargs={"pk": review.pk})).status_code, 404)
        self.assertEqual(self.client.get(reverse("web-review-delete", kwargs={"pk": review.pk})).status_code, 404)
        edit_response = self.client.post(
            reverse("web-review-edit", kwargs={"pk": review.pk}),
            {"booking": self.completed_booking.pk, "rating": 1, "comment": "Unauthorized"},
        )
        delete_response = self.client.post(
            reverse("web-review-delete", kwargs={"pk": review.pk})
        )
        self.assertEqual(edit_response.status_code, 404)
        self.assertEqual(delete_response.status_code, 404)
        self.assertTrue(Review.objects.filter(pk=review.pk).exists())
