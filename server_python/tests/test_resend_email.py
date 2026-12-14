"""Unit tests for the Resend welcome-email client (standard library only)."""
import json
import os
import unittest
from unittest.mock import patch

from integrations import resend_email


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return json.dumps(self.payload).encode("utf-8")


class ResendWelcomeEmailTests(unittest.TestCase):
    @patch.dict(os.environ, {
        "RESEND_API_KEY": "re_test_only",
        "RESEND_FROM": "The Venture Orbital <info@ventureorbital.online>",
    }, clear=False)
    @patch("integrations.resend_email.urlopen")
    def test_sends_personalized_email_with_stable_idempotency_key(self, mocked_urlopen):
        mocked_urlopen.return_value = FakeResponse({"id": "email_test_123"})

        result = resend_email.send_welcome_email(
            "new-user@example.com",
            "<Founder>",
            "user-123",
        )

        self.assertEqual(result, {"sent": True, "id": "email_test_123"})
        request = mocked_urlopen.call_args.args[0]
        self.assertEqual(request.get_header("Idempotency-key"), "venture-orbital-welcome-user-123")

        payload = json.loads(request.data.decode("utf-8"))
        self.assertEqual(payload["to"], ["new-user@example.com"])
        self.assertIn("&lt;Founder&gt;", payload["html"])
        self.assertEqual(payload["from"], "The Venture Orbital <info@ventureorbital.online>")

    @patch.dict(os.environ, {"RESEND_API_KEY": "", "RESEND_FROM": ""}, clear=False)
    @patch("integrations.resend_email.urlopen")
    def test_missing_credentials_does_not_make_network_request(self, mocked_urlopen):
        result = resend_email.send_welcome_email("new-user@example.com", "Founder", "user-123")

        self.assertFalse(result["sent"])
        self.assertIn("RESEND_API_KEY", result["error"])
        mocked_urlopen.assert_not_called()


if __name__ == "__main__":
    unittest.main()
