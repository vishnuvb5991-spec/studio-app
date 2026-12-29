"""
Automated tests for Accounts authentication and profile endpoints.
"""

from rest_framework import status
from rest_framework.test import APITestCase

from .models import User


class AccountsAuthTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="testuser",
            email="testuser@example.com",
            password="StrongPassword123!",
            first_name="Test",
            user_type="customer",
        )

    def test_unauthenticated_profile_is_rejected(self):
        response = self.client.get("/api/v1/auth/profile/")
        self.assertIn(
            response.status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )

    def test_authenticated_profile_returns_user_data(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.get("/api/v1/auth/profile/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["email"], "testuser@example.com")

    def test_user_str_representation(self):
        self.assertEqual(str(self.user), "testuser@example.com (customer)")
