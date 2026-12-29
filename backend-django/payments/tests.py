"""
Automated tests for payment security headers and rate limiting middleware.
"""

from django.http import JsonResponse
from django.test import RequestFactory, SimpleTestCase

from .middleware import PaymentSecurityMiddleware, RateLimitMiddleware


class PaymentMiddlewareTests(SimpleTestCase):
    def setUp(self):
        self.factory = RequestFactory()

    def test_payment_security_headers_are_set(self):
        middleware = PaymentSecurityMiddleware(lambda req: JsonResponse({"ok": True}))
        request = self.factory.post("/api/v1/payments/create-order/")
        response = middleware(request)
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")
        self.assertEqual(response["X-Frame-Options"], "DENY")
        self.assertEqual(response["Referrer-Policy"], "strict-origin-when-cross-origin")

    def test_rate_limit_blocks_sixth_create_order_request(self):
        middleware = RateLimitMiddleware(lambda req: JsonResponse({"ok": True}))
        for _ in range(5):
            request = self.factory.post(
                "/api/v1/payments/create-order/",
                REMOTE_ADDR="127.0.0.10",
            )
            response = middleware(request)
            self.assertEqual(response.status_code, 200)

        sixth_request = self.factory.post(
            "/api/v1/payments/create-order/",
            REMOTE_ADDR="127.0.0.10",
        )
        blocked_response = middleware(sixth_request)
        self.assertEqual(blocked_response.status_code, 429)
