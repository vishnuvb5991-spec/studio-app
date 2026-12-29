"""
Automated tests for Bookings API, permissions, and health check.
"""

from datetime import date, time, timedelta
from decimal import Decimal

from django.test import TestCase
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import StudioProfile, User
from .models import Booking, BookingNote, Service


class HealthCheckTests(APITestCase):
    def test_health_endpoint_returns_healthy(self):
        response = self.client.get("/api/v1/health/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json()["status"], "healthy")


class BookingModelTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username="studioowner",
            email="owner@example.com",
            password="StrongPassword123!",
            first_name="Owner",
            user_type="studio_owner",
        )
        self.customer = User.objects.create_user(
            username="customer1",
            email="customer1@example.com",
            password="StrongPassword123!",
            first_name="Customer",
            user_type="customer",
        )
        self.studio = StudioProfile.objects.create(
            user=self.owner,
            studio_name="Test Studio",
            address="123 Main St",
            city="Thrissur",
            state="Kerala",
            pincode="680001",
        )

    def test_balance_amount_is_computed_on_save(self):
        booking = Booking.objects.create(
            studio=self.studio,
            customer=self.customer,
            event_type="wedding",
            event_name="Sample Wedding",
            event_date=date.today() + timedelta(days=10),
            event_time=time(10, 0),
            venue_name="Grand Hall",
            venue_address="Thrissur",
            total_amount=Decimal("50000.00"),
            advance_amount=Decimal("15000.00"),
        )
        self.assertEqual(booking.balance_amount, Decimal("35000.00"))


class BookingAPITests(APITestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username="owner_api",
            email="owner_api@example.com",
            password="StrongPassword123!",
            first_name="Owner",
            user_type="studio_owner",
        )
        self.customer_a = User.objects.create_user(
            username="customer_a",
            email="a@example.com",
            password="StrongPassword123!",
            first_name="Alice",
            user_type="customer",
        )
        self.customer_b = User.objects.create_user(
            username="customer_b",
            email="b@example.com",
            password="StrongPassword123!",
            first_name="Bob",
            user_type="customer",
        )
        self.studio = StudioProfile.objects.create(
            user=self.owner,
            studio_name="API Studio",
            address="456 Studio Rd",
            city="Thrissur",
            state="Kerala",
            pincode="680001",
        )
        self.active_service = Service.objects.create(
            studio=self.studio,
            name="Wedding Photography",
            service_type="photography",
            description="Full day coverage",
            price=Decimal("25000.00"),
            duration_hours=8,
            is_active=True,
        )
        self.inactive_service = Service.objects.create(
            studio=self.studio,
            name="Archived Package",
            service_type="package",
            description="No longer offered",
            price=Decimal("10000.00"),
            duration_hours=4,
            is_active=False,
        )
        self.booking_a = Booking.objects.create(
            studio=self.studio,
            customer=self.customer_a,
            event_type="wedding",
            event_name="Alice Wedding",
            event_date=date.today() + timedelta(days=3),
            event_time=time(11, 0),
            venue_name="City Hall",
            venue_address="Thrissur",
            total_amount=Decimal("25000.00"),
            advance_amount=Decimal("5000.00"),
        )
        self.booking_b = Booking.objects.create(
            studio=self.studio,
            customer=self.customer_b,
            event_type="engagement",
            event_name="Bob Engagement",
            event_date=date.today() + timedelta(days=5),
            event_time=time(16, 0),
            venue_name="Lakeview",
            venue_address="Kochi",
            total_amount=Decimal("15000.00"),
            advance_amount=Decimal("3000.00"),
        )

    def test_unauthenticated_bookings_request_is_rejected(self):
        response = self.client.get("/api/v1/bookings/")
        self.assertIn(
            response.status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )

    def test_customer_only_sees_own_bookings(self):
        self.client.force_authenticate(user=self.customer_a)
        response = self.client.get("/api/v1/bookings/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        results = response.data.get("results", response.data)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["event_name"], "Alice Wedding")

    def test_customer_cannot_view_other_customers_booking(self):
        self.client.force_authenticate(user=self.customer_a)
        response = self.client.get(f"/api/v1/bookings/{self.booking_b.id}/")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_studio_owner_sees_dashboard_stats(self):
        self.client.force_authenticate(user=self.owner)
        response = self.client.get("/api/v1/bookings/dashboard_stats/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["total_bookings"], 2)
        self.assertEqual(response.data["pending_bookings"], 2)

    def test_update_status_accepts_valid_and_rejects_invalid(self):
        self.client.force_authenticate(user=self.owner)
        ok_res = self.client.post(
            f"/api/v1/bookings/{self.booking_a.id}/update_status/",
            {"status": "confirmed"},
            format="json",
        )
        self.assertEqual(ok_res.status_code, status.HTTP_200_OK)
        self.booking_a.refresh_from_db()
        self.assertEqual(self.booking_a.status, "confirmed")

        bad_res = self.client.post(
            f"/api/v1/bookings/{self.booking_a.id}/update_status/",
            {"status": "unknown_status"},
            format="json",
        )
        self.assertEqual(bad_res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_add_note_creates_booking_note(self):
        self.client.force_authenticate(user=self.owner)
        res = self.client.post(
            f"/api/v1/bookings/{self.booking_a.id}/add_note/",
            {"content": "Bring extra lighting kit"},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(BookingNote.objects.filter(booking=self.booking_a).count(), 1)

    def test_customer_only_sees_active_services(self):
        self.client.force_authenticate(user=self.customer_a)
        res = self.client.get("/api/v1/bookings/services/")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        results = res.data.get("results", res.data)
        names = [item["name"] for item in results]
        self.assertIn("Wedding Photography", names)
        self.assertNotIn("Archived Package", names)
