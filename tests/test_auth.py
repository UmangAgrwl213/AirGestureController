import asyncio
import os
import threading
import unittest
from unittest.mock import AsyncMock, MagicMock, patch
from pydantic import ValidationError

os.environ.update(
    {
        "SESSION_SECRET": "test-session-secret-0123456789-abcdef",
        "SESSION_COOKIE_SECURE": "false",
        "GOOGLE_ALLOWED_EMAILS": "owner@example.com",
        "GOOGLE_CLIENT_ID": "test-client.apps.googleusercontent.com",
        "GOOGLE_CLIENT_SECRET": "test-client-secret",
        "GOOGLE_REDIRECT_URI": "http://testserver/auth/callback",
    }
)

from fastapi.testclient import TestClient

import server


class GoogleAuthTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(server.app)

    def test_dashboard_redirects_and_api_requires_authentication(self):
        dashboard = self.client.get("/", follow_redirects=False)
        config = self.client.get("/config")

        self.assertEqual(dashboard.status_code, 303)
        self.assertEqual(dashboard.headers["location"], "/auth/login")
        self.assertEqual(config.status_code, 401)

    def test_verified_allowed_google_user_can_access_dashboard(self):
        user_info = {
            "sub": "google-user-id",
            "email": "OWNER@example.com",
            "email_verified": True,
            "name": "Dashboard Owner",
        }
        with patch.object(
            server.oauth.google,
            "authorize_access_token",
            new=AsyncMock(return_value={"userinfo": user_info}),
        ):
            callback = self.client.get("/auth/callback", follow_redirects=False)

        dashboard = self.client.get("/")

        self.assertEqual(callback.status_code, 303)
        self.assertEqual(dashboard.status_code, 200)
        self.assertIn(b"OWNER@example.com", dashboard.content)

    def test_unlisted_google_user_is_rejected(self):
        user_info = {
            "sub": "other-google-user-id",
            "email": "other@example.com",
            "email_verified": True,
        }
        with patch.object(
            server.oauth.google,
            "authorize_access_token",
            new=AsyncMock(return_value={"userinfo": user_info}),
        ):
            response = self.client.get("/auth/callback")

        self.assertEqual(response.status_code, 403)

    def test_config_rejects_unsafe_mapping_names(self):
        with self.assertRaises(ValidationError):
            server.ConfigModel(
                settings={},
                mappings={"<script>": {"action": "press", "key": "space"}},
            )

    def test_engine_callback_broadcasts_from_worker_thread(self):
        async def verify_broadcast():
            previous_loop = server.state.event_loop
            previous_queues = server.state.event_queues
            server.state.event_loop = asyncio.get_running_loop()
            first_queue = asyncio.Queue()
            second_queue = asyncio.Queue()
            server.state.event_queues = {first_queue, second_queue}
            try:
                worker = threading.Thread(
                    target=server.engine_callback,
                    args=("ENGINE_CONNECTED_TO_HARDWARE",),
                )
                worker.start()
                worker.join()
                messages = await asyncio.wait_for(
                    asyncio.gather(first_queue.get(), second_queue.get()),
                    timeout=1,
                )
                self.assertEqual(
                    messages,
                    ["ENGINE_CONNECTED_TO_HARDWARE", "ENGINE_CONNECTED_TO_HARDWARE"],
                )
            finally:
                server.state.event_loop = previous_loop
                server.state.event_queues = previous_queues

        asyncio.run(verify_broadcast())

    def test_stale_engine_events_are_ignored(self):
        current_engine = object()
        stale_engine = object()
        event_queue = asyncio.Queue()
        previous_engine = server.state.engine
        previous_queues = server.state.event_queues
        server.state.engine = current_engine
        server.state.event_queues = {event_queue}
        try:
            server._handle_engine_event("ENGINE_RESOURCES_RELEASED", stale_engine)
            self.assertIs(server.state.engine, current_engine)
            self.assertTrue(event_queue.empty())
        finally:
            server.state.engine = previous_engine
            server.state.event_queues = previous_queues

    def test_second_toggle_stops_engine_while_camera_is_starting(self):
        engine = MagicMock()
        engine.is_alive.return_value = True
        previous_engine = server.state.engine
        server.state.engine = None
        try:
            with (
                patch.object(server, "GestureEngine", return_value=engine),
                patch("builtins.open", MagicMock()),
                patch.object(server.json, "load", return_value={"settings": {}}),
            ):
                started = asyncio.run(server.toggle_engine(user={}))
                stopped = asyncio.run(server.toggle_engine(user={}))

            self.assertEqual(started, {"status": "starting"})
            self.assertEqual(stopped, {"status": "stopped"})
            engine.start.assert_called_once_with()
            engine.stop.assert_called_once_with()
            self.assertIsNone(server.state.engine)
        finally:
            server.state.engine = previous_engine


if __name__ == "__main__":
    unittest.main()
