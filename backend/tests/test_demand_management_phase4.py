import os
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier
from unittest import skipUnless
from unittest.mock import patch

from alembic.migration import MigrationContext
from alembic.operations import Operations
from fastapi.testclient import TestClient
from sqlalchemy import func, inspect, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from test_courses import CourseTestCase, load_migration
from app.main import app
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.english_class import EnglishClass
from app.models.registration_request import RegistrationRequest, RegistrationRequestHistory
from app.models.class_session import ClassSession
from app.models.room_allocation import RoomAllocation
from app.models.teacher_assignment import TeacherAssignment
from app.services.session_lifecycle import LOCAL_TIMEZONE


class DemandManagementTests(CourseTestCase):
    def setUp(self):
        super().setUp()
        self.course = self.create(default_min_students=2, default_max_students=4)
        self.consultant = self.add_user("consultant", "active")
        self.staff = self.auth(self.consultant)
        self.student = self.add_user("student", "active")
        self.student_headers = self.auth(self.student)
        self.first = self.demand(self.student_headers)

    def demand(self, headers=None, course=None, pattern="246", shift="evening_1"):
        response = self.client.post("/student/registration-requests", headers=headers or self.auth(self.add_user("student", "active")), json={
            "course_id": (course or self.course)["id"], "study_pattern": pattern, "shift_code": shift,
        })
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def new_class(self, **changes):
        response = self.client.post("/staff/classes", headers=self.staff, json={
            "course_id": self.course["id"], "study_pattern": "246", "shift_code": "evening_1", **changes,
        })
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def assign(self, item, requests=None, headers=None):
        return self.client.post("/staff/registration-requests/assign", headers=headers or self.staff, json={
            "class_id": item["id"], "request_ids": [r["id"] for r in (requests or [self.first])],
        })

    def detail(self, request=None):
        response = self.client.get("/staff/registration-requests/" + (request or self.first)["id"], headers=self.staff)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def counts(self):
        with Session(self.engine) as db:
            return tuple(db.scalar(select(func.count()).select_from(model)) for model in (Enrollment, RegistrationRequestHistory))

    def change(self, action, request=None, **data):
        return self.client.request("PATCH" if action == "preferences" else "POST",
                                   f"/staff/registration-requests/{(request or self.first)['id']}/{action}", headers=self.staff, json=data)

    def test_summary_counts_all_pages_and_orders_groups(self):
        at = datetime(2026, 1, 1, tzinfo=timezone.utc)
        for index in range(24):
            student = self.add_user("student", "active")
            with Session(self.engine) as db:
                db.add(RegistrationRequest(student_id=student.id, course_id=uuid.UUID(self.course["id"]),
                                           study_pattern="357" if index < 16 else "246", shift_code="evening_2",
                                           status="pending", created_at=at + timedelta(minutes=index)))
                db.commit()
        response = self.client.get("/staff/registration-requests/demand-summary", headers=self.staff)
        self.assertEqual(response.status_code, 200, response.text)
        summary = response.json()
        self.assertEqual((summary["total_waiting_students"], summary["total_groups"], summary["groups_at_minimum"]), (25, 3, 2))
        self.assertEqual([g["waiting_students"] for g in summary["groups"]], [16, 8, 1])
        page = self.client.get("/staff/registration-requests", headers=self.staff, params={"limit": 1, "study_pattern": "357", "shift_code": "evening_2", "course_id": self.course["id"]}).json()
        self.assertEqual((page["total"], len(page["items"])), (16, 1))
        self.assertEqual(self.client.get("/staff/registration-requests/demand-summary", headers=self.staff, params={"q": self.student.email}).json()["total_waiting_students"], 1)
        self.assertEqual(self.client.get("/staff/registration-requests/demand-summary", headers=self.staff, params={"q": "%_"}).json()["total_waiting_students"], 0)

    def test_summary_minimum_missing_is_not_fabricated(self):
        with Session(self.engine) as db:
            item = db.get(Course, uuid.UUID(self.course["id"]))
            item.default_min_students = item.default_max_students = None
            db.commit()
        summary = self.client.get("/staff/registration-requests/demand-summary", headers=self.headers).json()
        self.assertEqual(summary["groups_at_minimum"], 0)
        self.assertIsNone(summary["groups"][0]["minimum_reached"])

    def test_single_assignment_does_not_require_minimum_teacher_or_room(self):
        item = self.new_class()
        response = self.assign(item)
        self.assertEqual(response.status_code, 200, response.text)
        enrollment = response.json()["items"][0]
        detail = self.detail()
        self.assertEqual((detail["status"], detail["requested_class_id"], detail["created_at"]), ("approved", item["id"], self.first["created_at"]))
        self.assertEqual(detail["reviewed_by"], str(self.consultant.id))
        event = detail["history"][-1]
        self.assertEqual((event["action"], event["actor_id"], event["related_class_id"]), ("assign", str(self.consultant.id), item["id"]))
        student_detail = self.client.get(f"/student/registration-requests/{self.first['id']}", headers=self.student_headers).json()
        self.assertEqual((student_detail["enrollment_class_id"], student_detail["enrollment_class_status"]), (item["id"], "pending"))
        my_classes = self.client.get("/learning-progress/me/classes", headers=self.student_headers)
        self.assertEqual(my_classes.status_code, 200, my_classes.text)
        self.assertIn(item["id"], {row["class_id"] for row in my_classes.json()["items"]})
        current = self.client.get(f"/admin/classes/{item['id']}", headers=self.headers).json()
        self.assertEqual(current["status"], "pending")
        listing = self.client.get("/admin/classes", headers=self.headers, params={"q": item["name"]}).json()
        self.assertEqual(listing["items"][0]["active_students"], 1)
        with Session(self.engine) as db:
            self.assertEqual(db.get(Enrollment, uuid.UUID(enrollment["id"])).request_id, uuid.UUID(self.first["id"]))
            for model in (TeacherAssignment, RoomAllocation, ClassSession):
                self.assertEqual(db.scalar(select(func.count()).select_from(model)), 0)

    def test_batch_assignment_is_complete_and_visible_in_enrollments(self):
        requests = [self.first, self.demand(), self.demand()]
        item = self.new_class()
        response = self.assign(item, requests, self.headers)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["total"], 3)
        self.assertEqual(len({r["id"] for r in response.json()["items"]}), 3)
        self.assertEqual(self.client.get("/staff/enrollments", headers=self.staff, params={"class_id": item["id"]}).json()["total"], 3)
        self.assertEqual(self.client.get("/staff/registration-requests/demand-summary", headers=self.staff).json()["total_waiting_students"], 0)

    def test_wrong_course_pattern_shift_and_mixed_group_rejected(self):
        other = self.create(name="Other course")
        for changes in ({"course_id": other["id"]}, {"study_pattern": "357"}, {"shift_code": "evening_2"}):
            item = self.new_class(**changes)
            self.assertEqual(self.assign(item).status_code, 409)
        item = self.new_class()
        mixed = self.demand(pattern="357")
        self.assertEqual(self.assign(item, [self.first, mixed]).status_code, 409)
        self.assertEqual(self.counts()[0], 0)
        self.assertEqual(self.detail()["status"], "pending")

    def test_ongoing_completed_missing_and_full_classes_rejected(self):
        for status in ("ongoing", "completed"):
            item = self.new_class()
            with Session(self.engine) as db:
                db.get(EnglishClass, uuid.UUID(item["id"])).status = status
                db.commit()
            self.assertEqual(self.assign(item).status_code, 409)
        self.assertEqual(self.assign({"id": str(uuid.uuid4())}).status_code, 404)
        with Session(self.engine) as db:
            db.get(Course, uuid.UUID(self.course["id"])).default_max_students = 2
            db.commit()
        item = self.new_class()
        self.assertEqual(self.assign(item, [self.demand(), self.demand()]).status_code, 200)
        self.assertEqual(self.assign(item).status_code, 409)

    def test_inactive_deleted_course_cannot_assign_but_demands_remain(self):
        item = self.new_class()
        for field, value in (("status", "inactive"), ("deleted_at", datetime.now(timezone.utc))):
            with Session(self.engine) as db:
                course = db.get(Course, uuid.UUID(self.course["id"]))
                course.status = "active"
                setattr(course, field, value)
                db.commit()
            self.assertEqual(self.assign(item).status_code, 409)
            options = self.client.get("/staff/registration-classes", headers=self.staff, params={"course_id": self.course["id"], "study_pattern": "246", "shift_code": "evening_1"})
            self.assertEqual(options.status_code, 200, options.text)
            self.assertEqual(options.json()["total"], 0)
        self.assertEqual(self.detail()["status"], "pending")

    def test_batch_invalid_request_rolls_back_entire_selection(self):
        second = self.demand()
        self.assertEqual(self.change("cancel", second, student_agreed=True, note="Không còn nhu cầu").status_code, 200)
        before = self.counts()
        item = self.new_class()
        self.assertEqual(self.assign(item, [self.first, second]).status_code, 409)
        self.assertEqual(self.counts(), before)
        self.assertEqual(self.detail()["status"], "pending")
        self.assertEqual(self.assign(item, [self.first, {"id": str(uuid.uuid4())}]).status_code, 404)
        self.assertEqual(self.counts(), before)

    def test_batch_insufficient_space_or_commit_failure_is_atomic(self):
        requests = [self.first, self.demand(), self.demand()]
        with Session(self.engine) as db:
            db.get(Course, uuid.UUID(self.course["id"])).default_max_students = 2
            db.commit()
        item = self.new_class()
        before = self.counts()
        self.assertEqual(self.assign(item, requests).status_code, 409)
        self.assertEqual(self.counts(), before)
        with patch.object(Session, "commit", side_effect=OperationalError("private", {}, Exception("private"))):
            response = self.assign(item, requests[:2])
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("private", response.text)
        self.assertEqual(self.counts(), before)
        self.assertTrue(all(self.detail(request)["status"] == "pending" for request in requests))

    def test_one_course_rule_rechecked_during_assignment(self):
        item = self.new_class()
        other = self.create()
        legacy = EnglishClass(name="Legacy active", course_id=uuid.UUID(other["id"]), min_students=1, max_students=10, study_pattern="357", shift_code="evening_2")
        with Session(self.engine) as db:
            db.add(legacy); db.flush()
            request = RegistrationRequest(student_id=self.student.id, requested_class_id=legacy.id, status="approved")
            db.add(request); db.flush()
            db.add(Enrollment(request_id=request.id, student_id=self.student.id, class_id=legacy.id, status="active")); db.commit()
        self.assertEqual(self.assign(item).status_code, 409)
        self.assertEqual(self.detail()["status"], "pending")

    def test_preferences_preserve_request_identity_time_and_audit_old_new(self):
        response = self.change("preferences", study_pattern="357", shift_code="evening_2", student_agreed=True, note="Đã trao đổi, học viên đồng ý")
        self.assertEqual(response.status_code, 200, response.text)
        current = response.json()
        self.assertEqual((current["id"], current["created_at"], current["course_id"]), (self.first["id"], self.first["created_at"], self.course["id"]))
        event = current["history"][-1]
        self.assertEqual((event["old_study_pattern"], event["new_study_pattern"], event["old_shift_code"], event["new_shift_code"]), ("246", "357", "evening_1", "evening_2"))
        self.assertEqual((event["actor_id"], event["action"], event["to_status"]), (str(self.consultant.id), "adjust_preferences", "pending"))
        self.assertTrue(event["note"] and event["created_at"])
        detail = self.client.get(f"/student/registration-requests/{self.first['id']}", headers=self.student_headers).json()
        self.assertEqual((detail["study_pattern"], detail["shift_code"]), ("357", "evening_2"))
        self.assertEqual(self.counts()[0], 0)

    def test_preferences_require_agreement_reason_valid_values_and_immutable_course(self):
        valid = {"study_pattern": "357", "shift_code": "evening_2", "student_agreed": True, "note": "Đồng ý đổi lịch"}
        for body in ({**valid, "student_agreed": False}, {k:v for k,v in valid.items() if k != "student_agreed"},
                     {**valid, "note": "  "}, {**valid, "study_pattern": "247"}, {**valid, "course_id": str(uuid.uuid4())}):
            self.assertEqual(self.change("preferences", **body).status_code, 422)
        self.assertEqual(self.change("preferences", **{**valid, "study_pattern": "246", "shift_code": "evening_1"}).status_code, 409)
        self.assertEqual(self.detail()["study_pattern"], "246")

    def test_cancel_and_reject_free_student_without_deleting_history(self):
        for action in ("cancel", "reject"):
            request = self.first if action == "cancel" else self.demand(self.student_headers)
            response = self.change(action, request, **({"student_agreed": True} if action == "cancel" else {}), note="Đã trao đổi với học viên")
            self.assertEqual(response.status_code, 200, response.text)
            current = response.json()
            self.assertEqual(current["status"], "cancelled" if action == "cancel" else "rejected")
            self.assertEqual((current["reviewed_by"], current["created_at"]), (str(self.consultant.id), request["created_at"]))
            self.assertEqual(current["history"][-1]["action"], action)
            self.assertIsNotNone(current["reviewed_at"])
        self.assertEqual(self.demand(self.student_headers)["status"], "pending")
        self.assertEqual(self.client.get("/student/registration-requests", headers=self.student_headers).json()["total"], 3)

    def test_decisions_require_reason_and_cannot_cancel_enrollment(self):
        self.assertEqual(self.change("cancel", note="Lý do", student_agreed=False).status_code, 422)
        self.assertEqual(self.change("cancel", note="", student_agreed=True).status_code, 422)
        self.assertEqual(self.change("reject").status_code, 422)
        item = self.new_class()
        self.assertEqual(self.assign(item).status_code, 200)
        for action, body in (("cancel", {"note":"Hủy", "student_agreed":True}), ("reject", {"note":"Từ chối"}),
                             ("preferences", {"note":"Đổi", "student_agreed":True, "study_pattern":"357", "shift_code":"evening_2"})):
            self.assertEqual(self.change(action, **body).status_code, 409)
        self.assertEqual(self.counts()[0], 1)
        self.assertEqual(self.detail()["enrollment"]["status"], "active")

    def test_old_approval_and_duplicate_payload_do_not_bypass_assignment(self):
        item = self.new_class()
        self.assertEqual(self.client.post(f"/staff/registration-requests/{self.first['id']}/approve", headers=self.staff).status_code, 409)
        for body in ({"request_ids":[]}, {"request_ids":[self.first["id"],self.first["id"]]}, {"request_ids":[self.first["id"]], "student_id":str(self.student.id)}):
            self.assertEqual(self.client.post("/staff/registration-requests/assign", headers=self.staff, json={"class_id":item["id"], **body}).status_code, 422)
        self.assertEqual(self.assign(item).status_code, 200)
        self.assertEqual(self.assign(item).status_code, 409)
        self.assertEqual(self.counts()[0], 1)

    def test_rbac_and_consultant_limits_unchanged(self):
        item = self.new_class()
        teacher_headers = self.auth(self.add_user("teacher", "active"))
        for headers in (self.student_headers, teacher_headers):
            for path in ("/staff/registration-requests/demand-summary", "/staff/registration-classes"):
                self.assertEqual(self.client.get(path, headers=headers).status_code, 403)
            self.assertEqual(self.assign(item, headers=headers).status_code, 403)
            self.assertEqual(self.client.patch(f"/staff/registration-requests/{self.first['id']}/preferences", headers=headers, json={"study_pattern":"357","shift_code":"evening_2","student_agreed":True,"note":"Đổi"}).status_code, 403)
            for action in ("cancel", "reject"):
                self.assertEqual(self.client.post(f"/staff/registration-requests/{self.first['id']}/{action}", headers=headers, json={"note":"Hủy","student_agreed":True} if action=="cancel" else {"note":"Từ chối"}).status_code, 403)
        self.assertEqual(self.client.patch(f"/student/registration-requests/{self.first['id']}/preferences", headers=self.student_headers, json={}).status_code, 404)
        self.assertEqual(self.client.post(f"/student/registration-requests/{self.first['id']}/cancel", headers=self.student_headers).status_code, 404)
        for method, path, data in (("put",f"/admin/classes/{item['id']}",{}), ("post","/admin/teacher-assignments",{}), ("post","/admin/courses",{})):
            self.assertEqual(getattr(self.client,method)(path,headers=self.staff,json=data).status_code,403)

    @skipUnless(os.getenv("STAFF_TEST_POSTGRES") == "1", "Requires PostgreSQL row locks")
    def test_concurrent_last_seat_and_duplicate_assignment(self):
        with Session(self.engine) as db:
            course = db.get(Course,uuid.UUID(self.course["id"]));course.default_min_students=1;course.default_max_students=1;db.commit()
        item = self.new_class();second = self.demand()
        def race(pairs):
            barrier=Barrier(len(pairs))
            def run(pair):
                target,request=pair
                with TestClient(app) as client:
                    barrier.wait(timeout=10)
                    return client.post("/staff/registration-requests/assign",headers=self.staff,json={"class_id":target["id"],"request_ids":[request["id"]]}).status_code
            with ThreadPoolExecutor(max_workers=len(pairs)) as pool:return list(pool.map(run,pairs))
        self.assertEqual(sorted(race([(item,self.first),(item,second)])),[200,409])
        pending = self.first if self.detail()["status"]=="pending" else second
        self.assertEqual(sorted(race([(self.new_class(),pending),(self.new_class(),pending)])),[200,409])
        self.assertEqual(self.counts()[0],2)

    @skipUnless(os.getenv("STAFF_TEST_POSTGRES") == "1", "Requires PostgreSQL row locks")
    def test_concurrent_overlapping_batches_are_atomic(self):
        requests=[self.first,self.demand(),self.demand()];item=self.new_class();barrier=Barrier(2)
        def run(batch):
            with TestClient(app) as client:
                barrier.wait(timeout=10)
                return client.post("/staff/registration-requests/assign",headers=self.staff,json={"class_id":item["id"],"request_ids":[r["id"] for r in batch]}).status_code
        with ThreadPoolExecutor(max_workers=2) as pool:codes=list(pool.map(run,[requests[:2],requests[1:]]))
        self.assertEqual(sorted(codes),[200,409]);self.assertEqual(self.counts()[0],2)

    def test_migration_preserves_legacy_and_phase3_requests_and_enrollment_constraint(self):
        with self.engine.begin() as c:
            tables=("registration_requests","registration_request_history","enrollments")
            before={t:c.exec_driver_sql(f"SELECT * FROM {t} ORDER BY id").mappings().all() for t in tables}
            migration=load_migration("c63f8b2a410e_demand_assignment_history.py")
            with Operations.context(MigrationContext.configure(c)):
                migration.downgrade();migration.upgrade()
            self.assertEqual(before,{t:c.exec_driver_sql(f"SELECT * FROM {t} ORDER BY id").mappings().all() for t in tables})
            indexes=inspect(c).get_indexes("enrollments")
            self.assertTrue(any(u["name"]=="uq_enrollments_active_request" and u["unique"] for u in indexes))
        self.assertEqual(self.change("preferences",study_pattern="357",shift_code="evening_2",student_agreed=True,note="Đồng ý").status_code,200)
        with self.engine.begin() as c,Operations.context(MigrationContext.configure(c)):
            with self.assertRaises(RuntimeError):migration.downgrade()

    def test_phase1_to_4_integration_and_class_start_requirements(self):
        demand_summary=self.client.get("/staff/registration-requests/demand-summary",headers=self.staff,params={"course_id":self.course["id"]})
        self.assertEqual(demand_summary.status_code,200,demand_summary.text)
        self.assertEqual(demand_summary.json()["total_waiting_students"],1)
        item=self.new_class()
        body={key:item[key] for key in ("name","course_id","min_students","max_students","study_pattern","shift_code","start_date","end_date")}
        start=lambda:self.client.put(f"/admin/classes/{item['id']}?action=start",headers=self.headers,json={**body,"status":"ongoing"})
        self.assertEqual(start().status_code,409)
        self.assertEqual(self.assign(item).status_code,200)
        self.assertEqual(start().status_code,409)
        second=self.demand();self.assertEqual(self.assign(item,[second]).status_code,200)
        self.assertEqual(start().status_code,409)
        teacher=self.add_user("teacher","active")
        assigned=self.client.post("/admin/teacher-assignments",headers=self.headers,json={"class_id":item["id"],"teacher_id":str(teacher.id)})
        self.assertEqual(assigned.status_code,201,assigned.text)
        opening=self.client.get(f"/admin/classes/{item['id']}/start-check",headers=self.headers)
        self.assertEqual(opening.status_code,200,opening.text);self.assertTrue(opening.json()["can_start"])
        response=start();self.assertEqual(response.status_code,200,response.text)
        opened=response.json();self.assertEqual(opened["start_date"],opening.json()["teaching_start_date"])
        today=datetime.now(LOCAL_TIMEZONE).date()
        self.assertEqual(opened["start_date"],str(today+timedelta(days=7-today.weekday())))
        with Session(self.engine) as db:self.assertEqual(db.scalar(select(func.count()).select_from(ClassSession)),0)
        room=self.client.post("/admin/rooms",headers=self.headers,json={"name":"Phase 4 Room","capacity":10})
        self.assertEqual(room.status_code,201,room.text)
        day=datetime.fromisoformat(opened["start_date"]).date();monday=day-timedelta(days=day.weekday())
        plan=self.client.post("/scheduling/week",headers=self.staff,json={"week_start":str(monday),"items":[{"class_id":item["id"],"session_date":str(day),"shift_code":"evening_1","room_id":room.json()["id"]}]})
        self.assertEqual(plan.status_code,201,plan.text)
        self.assertEqual(self.detail()["enrollment"]["status"],"active")
