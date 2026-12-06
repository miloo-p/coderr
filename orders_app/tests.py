from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from auth_app.models import CoderrUser
from orders_app.models import Order


# Create your tests here.
class OrderTests(APITestCase):
    def setUp(self):

        self.business_user = CoderrUser.objects.create_user(
            username="TestBusiness",
            email="example@mail.de",
            password="test123",
            type="business",
        )

        self.customer_user = CoderrUser.objects.create_user(
            username="TestCustomer",
            email="example@mail.de",
            password="test123",
            type="customer",
        )

        self.data = {
            "title": "Grafikdesign-Paket",
            "image": None,
            "description": "Ein umfassendes Grafikdesign-Paket für Unternehmen.",
            "details": [
                {
                    "title": "Basic Design",
                    "revisions": 2,
                    "delivery_time_in_days": 5,
                    "price": 100,
                    "features": ["Logo Design", "Visitenkarte"],
                    "offer_type": "basic",
                },
                {
                    "title": "Standard Design",
                    "revisions": 5,
                    "delivery_time_in_days": 7,
                    "price": 200,
                    "features": ["Logo Design", "Visitenkarte", "Briefpapier"],
                    "offer_type": "standard",
                },
                {
                    "title": "Premium Design",
                    "revisions": 10,
                    "delivery_time_in_days": 10,
                    "price": 500,
                    "features": ["Logo Design", "Visitenkarte", "Briefpapier", "Flyer"],
                    "offer_type": "premium",
                },
            ],
        }

        self.client.force_authenticate(user=self.business_user)
        response = self.client.post("/api/offers/", self.data, format="json")
        self.offer_detail_id = response.data["details"][0]["id"]
        self.client.force_authenticate(user=self.customer_user)

    def test_post_orders(self):
        url = reverse("orders")
        response = self.client.post(url, {"offer_detail_id": self.offer_detail_id}, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["price"], 100)
        self.assertEqual(response.data["business_user"], self.business_user.id)

    def test_post_orders_as_an_business_user(self):
        self.client.force_authenticate(user=self.business_user)

        url = reverse("orders")
        response = self.client.post(url, {"offer_detail_id": self.offer_detail_id}, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_post_orders_with_no_data(self):
        url = reverse("orders")
        response = self.client.post(url, {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_get_orders_as_an_business_user(self):
        url = reverse("orders")
        self.client.post(url, {"offer_detail_id": self.offer_detail_id}, format="json")
        self.client.force_authenticate(user=self.business_user)
        response = self.client.get(url, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_get_orders_as_an_unrelated_user(self):
        self.silent_user = CoderrUser.objects.create_user(
            username="SilentBusiness",
            email="example@mail.de",
            password="test123",
            type="business",
        )
        url = reverse("orders")
        self.client.post(url, {"offer_detail_id": self.offer_detail_id}, format="json")
        self.client.force_authenticate(user=self.silent_user)
        response = self.client.get(url, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 0)

    def test_patch_order_status_by_creator(self):
        url = reverse("orders")
        response = self.client.post(url, {"offer_detail_id": self.offer_detail_id}, format="json")
        self.client.force_authenticate(user=self.business_user)
        url = reverse("orders-detail", kwargs={"pk": response.data["id"]})
        response = self.client.patch(url, {"status": "completed"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["status"], "completed")

    def test_patch_order_status_by_different_user(self):
        self.different_user = CoderrUser.objects.create_user(
            username="differentBusiness",
            email="example@mail.de",
            password="test123",
            type="business",
        )
        url = reverse("orders")
        response = self.client.post(url, {"offer_detail_id": self.offer_detail_id}, format="json")
        self.client.force_authenticate(user=self.different_user)
        url = reverse("orders-detail", kwargs={"pk": response.data["id"]})
        response = self.client.patch(url, {"status": "completed"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_patch_order_with_invalid_data_by_creator(self):
        url = reverse("orders")
        response = self.client.post(url, {"offer_detail_id": self.offer_detail_id}, format="json")
        self.client.force_authenticate(user=self.business_user)
        url = reverse("orders-detail", kwargs={"pk": response.data["id"]})
        response = self.client.patch(url, {"status": "completed", "price": 1}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_delete_order_as_staff(self):
        staff_user = CoderrUser.objects.create_user(
            username="StaffUser", password="test123", type="business", is_staff=True
        )
        response = self.client.post(
            reverse("orders"), {"offer_detail_id": self.offer_detail_id}, format="json"
        )
        self.client.force_authenticate(user=staff_user)
        url = reverse("orders-detail", kwargs={"pk": response.data["id"]})
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(Order.objects.count(), 0)

    def test_delete_order_as_business_user(self):
        response = self.client.post(
            reverse("orders"), {"offer_detail_id": self.offer_detail_id}, format="json"
        )
        self.client.force_authenticate(user=self.business_user)
        url = reverse("orders-detail", kwargs={"pk": response.data["id"]})
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(Order.objects.count(), 1)

    def test_order_counts(self):
        response = self.client.post(
            reverse("orders"), {"offer_detail_id": self.offer_detail_id}, format="json"
        )
        count_url = reverse("order-count", kwargs={"business_user_id": self.business_user.id})
        completed_url = reverse(
            "completed-order-count", kwargs={"business_user_id": self.business_user.id}
        )
        self.assertEqual(self.client.get(count_url).data["order_count"], 1)

        self.client.force_authenticate(user=self.business_user)
        detail_url = reverse("orders-detail", kwargs={"pk": response.data["id"]})
        self.client.patch(detail_url, {"status": "completed"}, format="json")
        self.assertEqual(self.client.get(count_url).data["order_count"], 0)
        self.assertEqual(self.client.get(completed_url).data["completed_order_count"], 1)

    def test_order_count_for_non_business_user(self):
        url = reverse("order-count", kwargs={"business_user_id": self.customer_user.id})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class QuizChangeTestMixin:
    """Shared setup for PATCH and DELETE: a logged-in owner, his quiz and a foreign quiz."""

    def setUp(self):
        """Creates the owner with one quiz, another user with one quiz, and logs in the owner."""
        self.user = User.objects.create_user(username="testuser", password="testpassword123")
        self.quiz = create_quiz(self.user, title="Old Title")
        other_user = User.objects.create_user(username="otheruser", password="otherpassword123")
        self.foreign_quiz = create_quiz(other_user, title="Other Quiz")
        login_data = {"username": "testuser", "password": "testpassword123"}
        self.client.post("/api/login/", login_data, format="json")

    def detail_url(self, quiz_id):
        """Returns the detail URL for the given quiz id."""
        return f"/api/quizzes/{quiz_id}/"


class QuizPatchTests(QuizChangeTestMixin, APITestCase):
    """Tests for PATCH /api/quizzes/{id}/."""

    def patch_quiz(self, quiz_id, data):
        """Sends a PATCH request with the given body."""
        return self.client.patch(self.detail_url(quiz_id), data, format="json")

    def test_patch_title_only_returns_200_in_doc_format(self):
        """Only the title changes, the description stays, the answer has the doc format."""
        response = self.patch_quiz(self.quiz.id, {"title": "New Title"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["title"], "New Title")
        self.assertEqual(response.data["description"], "Description")
        quiz_keys = {
            "id",
            "title",
            "description",
            "created_at",
            "updated_at",
            "video_url",
            "questions",
        }
        self.assertEqual(set(response.data.keys()), quiz_keys)
        question_keys = {"id", "question_title", "question_options", "answer"}
        self.assertEqual(set(response.data["questions"][0].keys()), question_keys)

    def test_patch_is_saved_and_updates_updated_at(self):
        """The new title is in the database and updated_at moves forward."""
        old_updated_at = self.quiz.updated_at
        self.patch_quiz(self.quiz.id, {"title": "New Title"})
        self.quiz.refresh_from_db()
        self.assertEqual(self.quiz.title, "New Title")
        self.assertGreater(self.quiz.updated_at, old_updated_at)

    def test_blank_title_returns_400(self):
        """An empty title is rejected and nothing changes."""
        response = self.patch_quiz(self.quiz.id, {"title": ""})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.quiz.refresh_from_db()
        self.assertEqual(self.quiz.title, "Old Title")

    def test_foreign_quiz_returns_403(self):
        """A quiz of another user cannot be changed."""
        response = self.patch_quiz(self.foreign_quiz.id, {"title": "Hacked"})
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.foreign_quiz.refresh_from_db()
        self.assertEqual(self.foreign_quiz.title, "Other Quiz")

    def test_unknown_id_returns_404(self):
        """An id that does not exist returns 404."""
        response = self.patch_quiz(9999, {"title": "New Title"})
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_without_login_returns_401(self):
        """Without token cookies the user is not authenticated."""
        self.client.cookies.clear()
        response = self.patch_quiz(self.quiz.id, {"title": "New Title"})
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)


class QuizDeleteTests(QuizChangeTestMixin, APITestCase):
    """Tests for DELETE /api/quizzes/{id}/."""

    def test_delete_own_quiz_returns_204_and_removes_questions(self):
        """The quiz and all its questions are gone."""
        response = self.client.delete(self.detail_url(self.quiz.id))
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Quiz.objects.filter(id=self.quiz.id).exists())
        self.assertFalse(Question.objects.filter(quiz_id=self.quiz.id).exists())

    def test_foreign_quiz_returns_403(self):
        """A quiz of another user cannot be deleted."""
        response = self.client.delete(self.detail_url(self.foreign_quiz.id))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(Quiz.objects.filter(id=self.foreign_quiz.id).exists())

    def test_unknown_id_returns_404(self):
        """An id that does not exist returns 404."""
        response = self.client.delete(self.detail_url(9999))
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_without_login_returns_401(self):
        """Without token cookies the user is not authenticated."""
        self.client.cookies.clear()
        response = self.client.delete(self.detail_url(self.quiz.id))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertTrue(Quiz.objects.filter(id=self.quiz.id).exists())
