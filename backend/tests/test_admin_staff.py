import os
import secrets
import unittest
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier

# Isolated test credentials; never depend on the application's JWT secret.
os.environ["JWT_SECRET_KEY"] = secrets.token_urlsafe(64)
if os.getenv("STAFF_TEST_POSTGRES") != "1":
    os.environ.setdefault("DB_PASSWORD", secrets.token_urlsafe(32))

import jwt
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, delete, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from sqlalchemy.schema import CreateSchema, DropSchema

from postgres_guard import require_test_database_url
from auth_fixture import FIXTURE_PASSWORD_HASH, SessionAuthFixture

from app.core.security import JWT_SECRET_KEY, create_access_token
from app.database import SessionLocal, engine as application_engine, get_db
from app.db_base import Base
from app.main import app
from app.models.auth_session import AuthSession
from app.models.user import User


class StaffApprovalTests(SessionAuthFixture, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.postgres = os.getenv("STAFF_TEST_POSTGRES") == "1"
        if cls.postgres:
            cls.schema = "test_staff_" + uuid.uuid4().hex
            cls.engine = create_engine(
                require_test_database_url(application_engine.url),
                connect_args={
                    "connect_timeout": 5,
                    "options": "-c statement_timeout=10000 -c lock_timeout=5000",
                },
            ).execution_options(schema_translate_map={None: cls.schema})
            with cls.engine.begin() as connection:
                connection.execute(CreateSchema(cls.schema))
        else:
            cls.engine = create_engine(
                "sqlite://",
                connect_args={"check_same_thread": False},
                poolclass=StaticPool,
            )
        Base.metadata.create_all(cls.engine)

    @classmethod
    def tearDownClass(cls):
        if cls.postgres:
            with cls.engine.begin() as connection:
                connection.execute(DropSchema(cls.schema, cascade=True))
        cls.engine.dispose()

    def setUp(self):
        with Session(self.engine) as db:
            db.execute(delete(AuthSession))
            db.execute(delete(User))
            db.commit()

        def test_db():
            # Same session options as production; only the database differs.
            with SessionLocal(bind=self.engine) as db:
                yield db

        app.dependency_overrides[get_db] = test_db
        self.client = TestClient(app)
        self.addCleanup(app.dependency_overrides.clear)
        self.addCleanup(self.client.close)
        self.admin = self.add_user("admin", "active")
        self.teacher = self.add_user("teacher", "pending")
        self.consultant = self.add_user("consultant", "pending")

    def add_user(self, role, status):
        with Session(self.engine, expire_on_commit=False) as db:
            user = User(
                full_name="Test Staff",
                email=f"{uuid.uuid4().hex}@example.com",
                password_hash=FIXTURE_PASSWORD_HASH,
                role=role,
                status=status,
            )
            db.add(user)
            db.commit()
            return user

    def headers(self, user=None):
        return self.auth(user or self.admin)

    def approve(self, staff=None, headers=None):
        return self.client.post(
            f"/admin/staff/{(staff or self.teacher).id}/approve",
            headers=headers if headers is not None else self.headers(),
        )

    def assert_safe_response(self, data):
        self.assertNotIn("password_hash", data)
        self.assertNotIn("password", data)

    def test_pending_filters_roles_status_and_orders(self):
        for role, status in [
            ("student", "pending"), ("admin", "pending"),
            ("teacher", "active"), ("consultant", "inactive"),
        ]:
            self.add_user(role, status)
        response = self.client.get("/admin/staff/pending", headers=self.headers())
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual({u["id"] for u in data}, {str(self.teacher.id), str(self.consultant.id)})
        dates = [u["created_at"] for u in data]
        self.assertEqual(dates, sorted(dates))
        for user in data:
            self.assert_safe_response(user)

    def test_approval_persists_audit_and_removes_from_pending(self):
        for staff in (self.teacher, self.consultant):
            with self.subTest(role=staff.role):
                before = datetime.now(timezone.utc)
                response = self.approve(staff)
                self.assertEqual(response.status_code, 200)
                data = response.json()
                self.assertEqual(data["status"], "active")
                self.assertEqual(data["approved_by"], str(self.admin.id))
                self.assert_safe_response(data)
                with Session(self.engine) as db:
                    saved = db.get(User, staff.id)
                    self.assertEqual(saved.status, "active")
                    self.assertEqual(saved.approved_by, self.admin.id)
                    self.assertGreaterEqual(saved.approved_at.replace(tzinfo=timezone.utc), before)
        self.assertEqual(self.client.get("/admin/staff/pending", headers=self.headers()).json(), [])

    def test_authentication_errors(self):
        now = datetime.now(timezone.utc)
        payload = {"sub": str(self.admin.id), "type": "access", "iat": now, "exp": now + timedelta(minutes=5)}
        bad_tokens = ["invalid", create_access_token(uuid.uuid4())]
        variants = [
            {**payload, "exp": now - timedelta(seconds=1)},
            {**payload, "sub": "invalid-uuid"},
            {**payload, "type": "refresh"},
            {key: value for key, value in payload.items() if key != "exp"},
        ]
        bad_tokens.extend(jwt.encode(item, JWT_SECRET_KEY, algorithm="HS256") for item in variants)
        bad_tokens.append(jwt.encode(payload, secrets.token_urlsafe(64), algorithm="HS256"))
        auth_headers = [{}, {"Authorization": "Basic invalid"}]
        auth_headers.extend({"Authorization": f"Bearer {token}"} for token in bad_tokens)
        for index, headers in enumerate(auth_headers):
            with self.subTest(case=index):
                responses = [
                    self.client.get("/admin/staff/pending", headers=headers),
                    self.approve(headers=headers),
                ]
                for response in responses:
                    self.assertEqual(response.status_code, 401)
                    self.assertEqual(response.headers["www-authenticate"], "Bearer")

    def test_only_active_admin_is_allowed(self):
        for role, status in [
            ("admin", "pending"), ("admin", "inactive"),
            ("teacher", "active"), ("consultant", "active"), ("student", "active"),
        ]:
            with self.subTest(role=role, status=status):
                headers = self.role_headers(role, status)
                self.assertEqual(self.client.get("/admin/staff/pending", headers=headers).status_code, 403)
                self.assertEqual(self.approve(headers=headers).status_code, 403)
        with Session(self.engine) as db:
            self.assertEqual(db.get(User, self.teacher.id).status, "pending")

    def test_current_database_role_and_status_override_token_claims(self):
        headers = self.headers()
        with Session(self.engine) as db:
            db.get(User, self.admin.id).status = "inactive"
            db.commit()
        self.assertEqual(self.approve(headers=headers).status_code, 403)
        with Session(self.engine) as db:
            admin = db.get(User, self.admin.id)
            admin.status = "active"
            admin.role = "student"
            db.commit()
        self.assertEqual(self.approve(headers=headers).status_code, 403)

    def test_missing_and_malformed_ids(self):
        for staff_id, code in [(uuid.uuid4(), 404), ("invalid-uuid", 422)]:
            response = self.client.post(f"/admin/staff/{staff_id}/approve", headers=self.headers())
            self.assertEqual(response.status_code, code)

    def test_ineligible_targets_are_unchanged(self):
        for role, status in [
            ("admin", "pending"), ("student", "pending"),
            ("teacher", "active"), ("teacher", "inactive"),
            ("consultant", "active"), ("consultant", "inactive"),
        ]:
            with self.subTest(role=role, status=status):
                target = self.add_user(role, status)
                self.assertEqual(self.approve(target).status_code, 409)
                with Session(self.engine) as db:
                    saved = db.get(User, target.id)
                    self.assertEqual(saved.status, status)
                    self.assertIsNone(saved.approved_by)
                    self.assertIsNone(saved.approved_at)
        self.assertEqual(self.approve(self.admin).status_code, 409)

    def test_duplicate_approval_does_not_overwrite_audit(self):
        first = self.approve().json()
        second_admin = self.add_user("admin", "active")
        self.assertEqual(self.approve(headers=self.headers(second_admin)).status_code, 409)
        with Session(self.engine) as db:
            saved = db.get(User, self.teacher.id)
            self.assertEqual(str(saved.approved_by), first["approved_by"])
            self.assertEqual(saved.approved_at.isoformat(), first["approved_at"].replace("Z", "+00:00"))

    def test_register_approve_login_profile(self):
        for role in ("teacher", "consultant"):
            with self.subTest(role=role):
                password = secrets.token_urlsafe(24)
                email = f"{uuid.uuid4().hex}@example.com"
                response = self.client.post("/auth/register", json={
                    "full_name": "New Staff", "email": email,
                    "password": password, "role": role,
                })
                self.assertEqual(response.status_code, 201)
                self.assertEqual(response.json()["status"], "pending")
                self.assert_safe_response(response.json())
                login = {"email": email, "password": password}
                self.assertEqual(self.client.post("/auth/login", json=login).status_code, 403)
                approved = self.client.post(
                    f"/admin/staff/{response.json()['id']}/approve", headers=self.headers()
                )
                self.assertEqual(approved.status_code, 200)
                response = self.client.post("/auth/login", json=login)
                self.assertEqual(response.status_code, 200)
                headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
                profile = self.client.get("/auth/me", headers=headers)
                self.assertEqual(profile.status_code, 200)
                self.assertEqual(profile.json()["status"], "active")
                self.assert_safe_response(profile.json())
                self.assertEqual(self.client.get("/admin/staff/pending", headers=headers).status_code, 403)

    def test_concurrent_approval_on_postgres(self):
        if not self.postgres:
            self.skipTest("Set STAFF_TEST_POSTGRES=1 to verify PostgreSQL row locks")
        admins = [self.admin, self.add_user("admin", "active")]
        barrier = Barrier(2)

        def approve(admin):
            with TestClient(app) as client:
                barrier.wait(timeout=10)
                response = client.post(
                    f"/admin/staff/{self.teacher.id}/approve", headers=self.headers(admin)
                )
                return admin.id, response.status_code

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(approve, admins))
        self.assertEqual(sorted(code for _, code in results), [200, 409])
        winner = next(admin_id for admin_id, code in results if code == 200)
        with Session(self.engine) as db:
            saved = db.scalar(select(User).where(User.id == self.teacher.id))
            self.assertEqual(saved.approved_by, winner)


if __name__ == "__main__":
    unittest.main()
