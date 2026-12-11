import os
import tempfile
import unittest


_test_directory = tempfile.TemporaryDirectory()
os.environ["DATABASE_PATH"] = os.path.join(_test_directory.name, "test.db")
os.environ["ADMIN_EMAIL"] = "admin@example.test"
os.environ["ADMIN_PASSWORD"] = "Test-Admin-Password-123"
os.environ["SECRET_KEY"] = "test-secret-key-for-unit-tests"

import app as application  # noqa: E402


class ApiTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        application.app.config.update(TESTING=True)

    def setUp(self):
        with application.database_connection() as db:
            db.execute("DELETE FROM assistance_requests")
            db.execute("DELETE FROM reports")
            db.execute("DELETE FROM users WHERE role != 'admin'")
        application.init_db()
        self.client = application.app.test_client()
        self.csrf = self._csrf()

    def _csrf(self):
        response = self.client.get("/api/auth/csrf")
        self.assertEqual(response.status_code, 200)
        return response.get_json()["csrf_token"]

    def _post(self, path, data):
        return self.client.post(
            path,
            json=data,
            headers={"X-CSRF-Token": self.csrf},
        )

    def _login_admin(self):
        response = self._post("/api/auth/login", {
            "email": "admin@example.test",
            "password": "Test-Admin-Password-123",
        })
        self.assertEqual(response.status_code, 200, response.get_json())
        self.csrf = self._csrf()

    def _register_member(self, email="member@example.test"):
        response = self._post("/api/auth/register", {
            "name": "Community Member",
            "email": email,
            "password": "Member-Password-123",
        })
        self.assertEqual(response.status_code, 201, response.get_json())
        self.csrf = self._csrf()
        return response.get_json()["user"]

    def test_authentication_and_registration_validation(self):
        response = self._post("/api/auth/register", {
            "name": "Short Pass", "email": "short@example.test", "password": "short",
        })
        self.assertEqual(response.status_code, 400)
        self.assertIn("Password", response.get_json()["error"])
        self._register_member()
        me = self.client.get("/api/auth/me").get_json()["user"]
        self.assertEqual(me["email"], "member@example.test")
        self.assertEqual(me["role"], "user")

    def test_report_idempotency_validation_and_conflict_flag(self):
        self._register_member()
        report = {
            "client_id": "first-report",
            "category": "flood",
            "severity": "high",
            "description": "Water is rising at the north bridge.",
            "latitude": 34.0500,
            "longitude": -118.2500,
            "location_text": "North bridge",
            "client_created_at": "2026-12-11T08:00:00Z",
        }
        created = self._post("/api/reports", report)
        self.assertEqual(created.status_code, 201, created.get_json())
        repeated = self._post("/api/reports", report)
        self.assertEqual(repeated.status_code, 200)
        self.assertTrue(repeated.get_json()["duplicate_submission"])
        invalid = dict(report, client_id="bad-coordinate", latitude=120)
        self.assertEqual(self._post("/api/reports", invalid).status_code, 400)

        self.client.post("/api/auth/logout", headers={"X-CSRF-Token": self.csrf})
        self.csrf = self._csrf()
        self._register_member("second@example.test")
        conflict = dict(report, client_id="nearby-report", latitude=34.0505)
        flagged = self._post("/api/reports", conflict)
        self.assertEqual(flagged.status_code, 201, flagged.get_json())
        self.assertTrue(flagged.get_json()["report"]["conflict_flag"])

    def test_requests_and_admin_management(self):
        member = self._register_member()
        response = self._post("/api/requests", {
            "client_id": "water-request",
            "category": "water",
            "quantity": "12 cases",
            "description": "Drinking water for families at the school.",
            "location_text": "East school",
        })
        self.assertEqual(response.status_code, 201, response.get_json())
        self._post("/api/auth/logout", {})
        self.csrf = self._csrf()
        self._login_admin()
        bootstrap = self.client.get("/api/bootstrap").get_json()
        self.assertEqual(len(bootstrap["requests"]), 2)  # Seed request plus member request.
        status_response = self.client.patch(
            f"/api/requests/{response.get_json()['request']['id']}",
            json={"status": "accepted"},
            headers={"X-CSRF-Token": self.csrf},
        )
        self.assertEqual(status_response.status_code, 200)
        user_response = self.client.patch(
            f"/api/admin/users/{member['id']}",
            json={"role": "admin", "is_active": True},
            headers={"X-CSRF-Token": self.csrf},
        )
        self.assertEqual(user_response.status_code, 200)
        self.assertEqual(self.client.get("/api/admin/stats").status_code, 200)

    def test_csrf_and_member_admin_boundaries(self):
        self._register_member()
        forbidden = self.client.post("/api/requests", json={})
        self.assertEqual(forbidden.status_code, 403)
        malformed = self._post("/api/requests", [])
        self.assertEqual(malformed.status_code, 400)
        response = self.client.get("/api/admin/stats")
        self.assertEqual(response.status_code, 403)

    def test_admin_rejects_non_string_status_values(self):
        self._login_admin()
        report_id = self.client.get("/api/bootstrap").get_json()["reports"][0]["id"]
        response = self.client.patch(
            f"/api/reports/{report_id}",
            json={"status": []},
            headers={"X-CSRF-Token": self.csrf},
        )
        self.assertEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main()
