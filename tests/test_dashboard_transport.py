"""The dashboard builder signs in through the platform core (strategy_auth), against the in-process fake tenant."""
import _hermetic  # noqa: F401  (first: isolates the suite from the operator's environment)
import os
import sys
import unittest
from unittest import mock

_SCRIPTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skills", "strategy-dashboard", "scripts")
if _SCRIPTS not in sys.path:
    sys.path.insert(0, os.path.normpath(_SCRIPTS))

from fake_tenant import PROJECT_ID, FakeTenant  # noqa: E402
from sdc.transport import Connection, StrategyError  # noqa: E402

PASSWORD = "correct horse"  # the fake tenant's test user


class Transport(unittest.TestCase):
    def setUp(self):
        self.tenant = FakeTenant()
        self.addCleanup(self.tenant.close)

        @self.tenant.route("POST", r"/servlet/taskProc")
        def task(call, m):
            return 200, {"bs": "BS1"}, {}

    def env(self, **extra):
        values = {"MSTR_BASE": self.tenant.base, "MSTR_USER": "alice", "MSTR_PASSWORD": PASSWORD,
                  "MSTR_AUTH_METHOD": "password"}
        values.update(extra)
        return mock.patch.dict(os.environ, values)

    def test_password_session_is_signed_in_and_logged_out(self):
        with self.env(MSTR_PROJECT_ID=PROJECT_ID):
            with Connection.from_env() as conn:
                self.assertEqual(conn.http.headers["X-MSTR-ProjectID"], PROJECT_ID)
                self.assertEqual(conn.signin.method, "password")
                self.assertTrue(conn.user())
        self.assertEqual(self.tenant.count("POST", "/api/auth/login"), 1)
        self.assertEqual(self.tenant.count("POST", "/api/auth/logout"), 1)
        self.assertEqual(self.tenant.open_sessions, 0)

    def test_project_name_resolves_to_its_id(self):
        with self.env(MSTR_PROJECT_NAME="Tutorial"):
            with Connection.from_env() as conn:
                self.assertEqual(conn.project_id, PROJECT_ID)

    def test_unknown_project_fails_and_leaves_no_session(self):
        with self.env(MSTR_PROJECT_ID="F" * 32):
            with self.assertRaises(StrategyError):
                Connection.from_env()
        self.assertEqual(self.tenant.open_sessions, 0)

    def test_missing_settings_stop_before_any_request(self):
        with self.env(MSTR_BASE=""):
            with self.assertRaises(SystemExit):
                Connection.from_env()
        with self.env():
            with self.assertRaises(SystemExit):
                Connection.from_env()
        self.assertEqual(self.tenant.count(), 0)

    def test_task_posts_the_editor_form_with_the_session(self):
        with self.env(MSTR_PROJECT_ID=PROJECT_ID):
            with Connection.from_env() as conn:
                self.assertEqual(conn.task({"taskId": "getServerJSONResults"}), '{"bs": "BS1"}')
        call = self.tenant.calls_to("POST", "/servlet/taskProc")[0]
        headers = {k.lower(): v for k, v in call.headers.items()}
        self.assertTrue(headers.get("x-mstr-authtoken"))
        self.assertEqual(headers.get("x-mstr-projectid"), PROJECT_ID)
        self.assertTrue(headers.get("content-type", "").startswith("application/x-www-form-urlencoded"))
        self.assertIn("taskId=getServerJSONResults", str(call.body))

    def test_wrong_password_is_a_clean_exit(self):
        with self.env(MSTR_PROJECT_ID=PROJECT_ID, MSTR_PASSWORD="wrong-password"):
            with self.assertRaises(SystemExit):
                Connection.from_env()


if __name__ == "__main__":
    unittest.main()
