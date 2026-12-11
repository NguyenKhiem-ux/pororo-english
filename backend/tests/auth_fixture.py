import secrets

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.main import app
from app.models.user import User


_PASSWORD = secrets.token_urlsafe(32)
FIXTURE_PASSWORD_HASH = hash_password(_PASSWORD)


class SessionAuthFixture:
    def auth(self, user):
        # A fresh cookie jar prevents a second actor's login from revoking the first.
        with TestClient(app) as client:
            response = client.post("/auth/login", json={"email": user.email, "password": _PASSWORD})
            self.assertEqual(response.status_code, 200, "Fixture login failed")
            return {"Authorization": f"Bearer {response.json()['access_token']}"}

    def role_headers(self, role, status):
        user = self.add_user(role, "active")
        headers = self.auth(user)
        if status != "active":
            # Exercise authorization with an existing session after the account changes.
            with Session(self.engine) as db:
                db.get(User, user.id).status = status
                db.commit()
        return headers
