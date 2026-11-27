import os
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from modules.google_auth import GoogleAuthenticationError, authenticate_google_user


class GoogleDesktopAuthTests(unittest.TestCase):
    def setUp(self):
        self.environment = patch.dict(
            os.environ,
            {
                "GOOGLE_DESKTOP_CLIENT_ID": "desktop-client-id",
                "GOOGLE_DESKTOP_CLIENT_SECRET": "desktop-client-secret",
                "GOOGLE_ALLOWED_EMAILS": "owner@example.com",
            },
        )
        self.environment.start()
        self.addCleanup(self.environment.stop)

    @patch("modules.google_auth.id_token.verify_oauth2_token")
    @patch("modules.google_auth.InstalledAppFlow.from_client_config")
    def test_accepts_verified_allowlisted_google_account(self, make_flow, verify_token):
        flow = MagicMock()
        flow.run_local_server.return_value = SimpleNamespace(id_token="verified-token")
        make_flow.return_value = flow
        verify_token.return_value = {
            "email": "OWNER@example.com",
            "email_verified": True,
            "name": "Dashboard Owner",
        }

        user = authenticate_google_user()

        self.assertEqual(user["email"], "OWNER@example.com")
        self.assertEqual(user["name"], "Dashboard Owner")
        flow.run_local_server.assert_called_once_with(
            host="127.0.0.1",
            bind_addr="127.0.0.1",
            port=0,
            open_browser=True,
            timeout_seconds=180,
            authorization_prompt_message=None,
            success_message=(
                "AirGesture sign-in completed. You can close this browser tab "
                "and return to the desktop app."
            ),
            prompt="select_account",
            access_type="online",
        )

    @patch("modules.google_auth.id_token.verify_oauth2_token")
    @patch("modules.google_auth.InstalledAppFlow.from_client_config")
    def test_rejects_unlisted_google_account(self, make_flow, verify_token):
        flow = MagicMock()
        flow.run_local_server.return_value = SimpleNamespace(id_token="verified-token")
        make_flow.return_value = flow
        verify_token.return_value = {
            "email": "other@example.com",
            "email_verified": True,
        }

        with self.assertRaises(GoogleAuthenticationError):
            authenticate_google_user()

    def test_requires_desktop_oauth_credentials(self):
        with patch.dict(os.environ, {"GOOGLE_DESKTOP_CLIENT_ID": ""}):
            with self.assertRaises(GoogleAuthenticationError):
                authenticate_google_user()

    @patch("modules.google_auth.InstalledAppFlow.from_client_config")
    def test_reports_local_callback_timeout(self, make_flow):
        flow = MagicMock()
        flow.run_local_server.side_effect = AttributeError(
            "'NoneType' object has no attribute 'replace'"
        )
        make_flow.return_value = flow

        with self.assertRaisesRegex(
            GoogleAuthenticationError,
            "timed out before the browser returned",
        ):
            authenticate_google_user()

    @patch("modules.google_auth.id_token.verify_oauth2_token")
    @patch("modules.google_auth.InstalledAppFlow.from_client_config")
    def test_reports_authentication_progress(self, make_flow, verify_token):
        flow = MagicMock()
        flow.run_local_server.return_value = SimpleNamespace(id_token="verified-token")
        make_flow.return_value = flow
        verify_token.return_value = {
            "email": "owner@example.com",
            "email_verified": True,
        }
        progress = []

        authenticate_google_user(status_callback=progress.append)

        self.assertEqual(
            progress,
            [
                "OAuth credentials loaded. Starting the local callback listener...",
                "Browser callback received. Verifying the Google identity...",
                "Google identity verified. Completing desktop sign-in...",
            ],
        )


if __name__ == "__main__":
    unittest.main()
