# Danh mục API và quyền truy cập

113 cặp phương thức–đường dẫn trên 95 đường dẫn từ OpenAPI tại lần chạy. Quyền được đọc từ dependency của router và handler. Các điều kiện theo chủ sở hữu, trạng thái và thời gian nằm trong handler/service. Cột HTTP chỉ ghi nhận những request kiểm tra trực tiếp bằng helper có log rút gọn. Các request phát sinh riêng từ giao diện nằm ở ui-network.json.

| Endpoint | Quyền tại entry point | Handler và vị trí | HTTP trực tiếp có log |
|---|---|---|---|
| `GET /` | Công khai | [root](../../backend/app/main.py#L63) | — |
| `GET /health` | Công khai | [health_check](../../backend/app/main.py#L71) | — |
| `GET /admin/staff/pending` | admin | [get_pending_staff](../../backend/app/api/admin_staff.py#L21) | Có |
| `POST /admin/staff/{staff_id}/approve` | admin | [approve_staff](../../backend/app/api/admin_staff.py#L43) | Có |
| `GET /attendance` | admin, student, teacher | [list_attendance](../../backend/app/api/attendance.py#L233) | Có |
| `GET /attendance/me/classes` | student | [list_my_attendance_classes](../../backend/app/api/attendance.py#L217) | — |
| `GET /attendance/me/classes/{class_id}/history` | student | [my_attendance_history](../../backend/app/api/attendance.py#L224) | Có |
| `GET /attendance/statistics` | admin, student, teacher | [attendance_statistics](../../backend/app/api/attendance.py#L255) | — |
| `GET /class-sessions/{session_id}/attendance` | admin, teacher | [get_session_attendance](../../backend/app/api/attendance.py#L141) | Có |
| `PUT /class-sessions/{session_id}/attendance` | admin, teacher | [mark_batch](../../backend/app/api/attendance.py#L206) | Có |
| `PUT /class-sessions/{session_id}/attendance/{student_id}` | admin, teacher | [mark_one](../../backend/app/api/attendance.py#L194) | Có |
| `GET /admin/attendance-statistics/classes` | admin | [list_classes](../../backend/app/api/attendance_statistics.py#L19) | — |
| `GET /admin/attendance-statistics/classes/{class_id}/students` | admin | [class_students](../../backend/app/api/attendance_statistics.py#L28) | Có |
| `GET /admin/attendance-statistics/classes/{class_id}/students/{student_id}/history` | admin | [student_history](../../backend/app/api/attendance_statistics.py#L37) | — |
| `POST /auth/login` | Công khai | [login_user](../../backend/app/api/auth.py#L103) | Có |
| `POST /auth/logout` | Cookie/CSRF | [logout_login](../../backend/app/api/auth.py#L153) | — |
| `GET /auth/me` | Phiên active | [get_my_profile](../../backend/app/api/auth.py#L157) | Có |
| `POST /auth/refresh` | Cookie/CSRF | [refresh_login](../../backend/app/api/auth.py#L148) | — |
| `POST /auth/register` | Công khai | [register_user](../../backend/app/api/auth.py#L34) | Có |
| `POST /admin/class-sessions` (legacy) | admin | [create_session](../../backend/app/api/class_sessions.py#L137) | Có |
| `POST /admin/class-sessions/generate` (legacy) | admin | [generate_sessions](../../backend/app/api/class_sessions.py#L142) | — |
| `PATCH /admin/class-sessions/{session_id}/room` | admin | [admin_change_session_room](../../backend/app/api/class_sessions.py#L269) | — |
| `PATCH /admin/class-sessions/{session_id}/status` | admin | [update_session_status](../../backend/app/api/class_sessions.py#L147) | — |
| `GET /class-sessions` | admin, consultant, student, teacher | [list_sessions](../../backend/app/api/class_sessions.py#L72) | Có |
| `GET /class-sessions/{session_id}` | admin, consultant, student, teacher | [get_session](../../backend/app/api/class_sessions.py#L125) | Có |
| `POST /class-sessions/{session_id}/cancel` | admin, consultant | [consultant_cancel_session](../../backend/app/api/class_sessions.py#L289) | Có |
| `POST /class-sessions/{session_id}/confirm` | teacher | [teacher_confirm_session](../../backend/app/api/class_sessions.py#L305) | Có |
| `PATCH /class-sessions/{session_id}/room` | admin, consultant | [consultant_change_session_room](../../backend/app/api/class_sessions.py#L261) | Có |
| `GET /class-sessions/{session_id}/room-changes` | admin, consultant | [list_session_room_changes](../../backend/app/api/class_sessions.py#L277) | Có |
| `GET /admin/classes` | admin | [list_classes](../../backend/app/api/classes.py#L185) | Có |
| `POST /admin/classes` | admin | [create_class](../../backend/app/api/classes.py#L254) | Có |
| `DELETE /admin/classes/{class_id}` | admin | [delete_class](../../backend/app/api/classes.py#L367) | Có |
| `GET /admin/classes/{class_id}` | admin | [get_class](../../backend/app/api/classes.py#L220) | Có |
| `PUT /admin/classes/{class_id}` | admin | [update_class](../../backend/app/api/classes.py#L264) | Có |
| `GET /admin/classes/{class_id}/completion-check` | admin | [check_class_completion](../../backend/app/api/classes.py#L225) | Có |
| `PATCH /admin/classes/{class_id}/session-target` | admin | [set_legacy_session_target](../../backend/app/api/classes.py#L239) | — |
| `GET /admin/classes/{class_id}/start-check` | admin | [check_class_opening](../../backend/app/api/classes.py#L230) | Có |
| `GET /admin/consultants` | admin | [list_consultants](../../backend/app/api/consultants.py#L19) | — |
| `GET /admin/consultants/{consultant_id}` | admin | [get_consultant](../../backend/app/api/consultants.py#L30) | Có |
| `PUT /admin/consultants/{consultant_id}` | admin | [update_consultant](../../backend/app/api/consultants.py#L35) | Có |
| `POST /admin/consultants/{consultant_id}/lock` | admin | [lock_consultant](../../backend/app/api/consultants.py#L52) | Có |
| `POST /admin/consultants/{consultant_id}/unlock` | admin | [unlock_consultant](../../backend/app/api/consultants.py#L57) | Có |
| `GET /admin/courses` | admin | [list_courses](../../backend/app/api/courses.py#L32) | Có |
| `POST /admin/courses` | admin | [create_course](../../backend/app/api/courses.py#L67) | Có |
| `DELETE /admin/courses/{course_id}` | admin | [delete_course](../../backend/app/api/courses.py#L90) | Có |
| `GET /admin/courses/{course_id}` | admin | [get_course](../../backend/app/api/courses.py#L62) | Có |
| `PUT /admin/courses/{course_id}` | admin | [update_course](../../backend/app/api/courses.py#L76) | Có |
| `GET /learning-progress/classes/{class_id}` | admin, teacher | [get_class_progress](../../backend/app/api/learning_progress.py#L272) | — |
| `GET /learning-progress/me` | student | [my_progress](../../backend/app/api/learning_progress.py#L177) | — |
| `GET /learning-progress/me/classes` | student | [my_classes](../../backend/app/api/learning_progress.py#L216) | — |
| `GET /learning-progress/me/classes/{class_id}` | student | [my_class_detail](../../backend/app/api/learning_progress.py#L231) | Có |
| `GET /learning-progress/students/{student_id}` | admin, teacher | [get_student_progress](../../backend/app/api/learning_progress.py#L245) | — |
| `GET /admin/learning-result-statistics/classes` | admin | [list_classes](../../backend/app/api/learning_result_statistics.py#L21) | — |
| `GET /admin/learning-result-statistics/classes/{class_id}/students` | admin | [class_students](../../backend/app/api/learning_result_statistics.py#L30) | Có |
| `GET /classes/{class_id}/learning-results` | admin, teacher | [class_learning_results](../../backend/app/api/learning_results.py#L104) | Có |
| `PATCH /classes/{class_id}/learning-results` | teacher | [patch_learning_results_batch](../../backend/app/api/learning_results.py#L166) | — |
| `PATCH /classes/{class_id}/learning-results/{student_id}` | teacher | [patch_learning_result](../../backend/app/api/learning_results.py#L149) | Có |
| `GET /learning-results` | admin, student, teacher | [list_learning_results](../../backend/app/api/learning_results.py#L184) | — |
| `GET /staff/enrollments` | admin, consultant | [list_enrollments](../../backend/app/api/registration_reviews.py#L146) | Có |
| `POST /staff/enrollments/{enrollment_id}/cancel` | admin, consultant | [cancel_enrollment](../../backend/app/api/registration_reviews.py#L167) | Có |
| `GET /staff/registration-classes` | admin, consultant | [get_registration_classes](../../backend/app/api/registration_reviews.py#L31) | — |
| `GET /staff/registration-requests` | admin, consultant | [list_requests](../../backend/app/api/registration_reviews.py#L40) | — |
| `GET /staff/registration-requests/{request_id}` | admin, consultant | [get_request](../../backend/app/api/registration_reviews.py#L68) | — |
| `POST /staff/registration-requests/{request_id}/approve` | admin, consultant | [approve_request](../../backend/app/api/registration_reviews.py#L97) | Có |
| `POST /staff/registration-requests/{request_id}/propose` | admin, consultant | [propose_class](../../backend/app/api/registration_reviews.py#L90) | — |
| `POST /staff/registration-requests/{request_id}/reject` | admin, consultant | [reject_request](../../backend/app/api/registration_reviews.py#L129) | Có |
| `GET /admin/room-allocations` | admin | [list_allocations](../../backend/app/api/room_allocations.py#L28) | — |
| `POST /admin/room-allocations` (legacy) | admin | [create_allocation](../../backend/app/api/room_allocations.py#L44) | Có |
| `PUT /admin/room-allocations/{allocation_id}` (legacy) | admin | [update_allocation](../../backend/app/api/room_allocations.py#L49) | — |
| `POST /admin/room-allocations/{allocation_id}/cancel` (legacy) | admin | [cancel_allocation](../../backend/app/api/room_allocations.py#L54) | — |
| `GET /admin/rooms` | admin | [list_rooms](../../backend/app/api/rooms.py#L52) | — |
| `POST /admin/rooms` | admin | [create_room](../../backend/app/api/rooms.py#L80) | Có |
| `DELETE /admin/rooms/{room_id}` | admin | [delete_room](../../backend/app/api/rooms.py#L100) | Có |
| `GET /admin/rooms/{room_id}` | admin | [get_room](../../backend/app/api/rooms.py#L75) | Có |
| `PUT /admin/rooms/{room_id}` | admin | [update_room](../../backend/app/api/rooms.py#L89) | Có |
| `GET /scheduling/availability` | admin, consultant | [availability](../../backend/app/api/scheduling.py#L134) | — |
| `GET /scheduling/classes` | admin, consultant | [scheduling_classes](../../backend/app/api/scheduling.py#L42) | Có |
| `GET /scheduling/classes/{class_id}/progress` | admin, consultant, student, teacher | [class_progress](../../backend/app/api/scheduling.py#L83) | — |
| `GET /scheduling/room-options` | admin, consultant | [room_options](../../backend/app/api/scheduling.py#L193) | — |
| `GET /scheduling/rooms` | admin, consultant | [scheduling_rooms](../../backend/app/api/scheduling.py#L103) | — |
| `POST /scheduling/sessions/{session_id}/makeup` | admin, consultant | [create_makeup_session](../../backend/app/api/scheduling.py#L297) | Có |
| `GET /scheduling/week` | admin, consultant, student, teacher | [get_week](../../backend/app/api/scheduling.py#L112) | Có |
| `POST /scheduling/week` | admin, consultant | [save_week](../../backend/app/api/scheduling.py#L237) | Có |
| `GET /student/registration-classes` | student | [get_registration_classes](../../backend/app/api/student_registrations.py#L62) | Có |
| `GET /student/registration-requests` | student | [get_my_requests](../../backend/app/api/student_registrations.py#L146) | — |
| `POST /student/registration-requests` | student | [submit_registration](../../backend/app/api/student_registrations.py#L123) | Có |
| `GET /student/registration-requests/summary` | student | [my_request_summaries](../../backend/app/api/student_registrations.py#L160) | Có |
| `GET /student/registration-requests/{request_id}` | student | [my_request_detail](../../backend/app/api/student_registrations.py#L187) | Có |
| `POST /student/registration-requests/{request_id}/confirm` | student | [confirm_proposal](../../backend/app/api/student_registrations.py#L215) | — |
| `POST /student/registration-requests/{request_id}/reject-proposal` | student | [reject_proposal](../../backend/app/api/student_registrations.py#L223) | — |
| `GET /admin/students` | admin | [list_students](../../backend/app/api/students.py#L62) | — |
| `GET /admin/students/{student_id}` | admin | [get_student](../../backend/app/api/students.py#L73) | Có |
| `PUT /admin/students/{student_id}` | admin | [update_student](../../backend/app/api/students.py#L95) | Có |
| `GET /admin/students/{student_id}/enrollments` | admin | [student_enrollments](../../backend/app/api/students.py#L78) | — |
| `POST /admin/students/{student_id}/lock` | admin | [lock_student](../../backend/app/api/students.py#L113) | Có |
| `POST /admin/students/{student_id}/unlock` | admin | [unlock_student](../../backend/app/api/students.py#L118) | Có |
| `GET /admin/teacher-assignments` | admin | [list_assignments](../../backend/app/api/teacher_assignments.py#L129) | — |
| `POST /admin/teacher-assignments` | admin | [create_assignment](../../backend/app/api/teacher_assignments.py#L150) | Có |
| `GET /admin/teacher-assignments/classes` | admin | [list_assignment_classes](../../backend/app/api/teacher_assignments.py#L85) | — |
| `GET /admin/teacher-assignments/teachers` | admin | [list_available_teachers](../../backend/app/api/teacher_assignments.py#L70) | — |
| `PUT /admin/teacher-assignments/{assignment_id}` | admin | [update_assignment](../../backend/app/api/teacher_assignments.py#L160) | — |
| `POST /admin/teacher-assignments/{assignment_id}/cancel` | admin | [cancel_assignment](../../backend/app/api/teacher_assignments.py#L187) | — |
| `GET /teacher/classes` | teacher | [list_classes](../../backend/app/api/teacher_classes.py#L60) | Có |
| `GET /teacher/classes/{class_id}` | teacher | [class_detail](../../backend/app/api/teacher_classes.py#L88) | Có |
| `GET /teacher/classes/{class_id}/attendance-statistics` | teacher | [class_attendance_statistics](../../backend/app/api/teacher_classes.py#L120) | Có |
| `GET /teacher/classes/{class_id}/attendance-statistics/students/{student_id}/history` | teacher | [class_student_history](../../backend/app/api/teacher_classes.py#L130) | — |
| `GET /teacher/classes/{class_id}/students` | teacher | [class_students](../../backend/app/api/teacher_classes.py#L97) | — |
| `GET /admin/teachers` | admin | [list_teachers](../../backend/app/api/teachers.py#L100) | Có |
| `GET /admin/teachers/{teacher_id}` | admin | [get_teacher](../../backend/app/api/teachers.py#L111) | Có |
| `PUT /admin/teachers/{teacher_id}` | admin | [update_teacher](../../backend/app/api/teachers.py#L139) | Có |
| `GET /admin/teachers/{teacher_id}/assignments` | admin | [teacher_history](../../backend/app/api/teachers.py#L119) | — |
| `POST /admin/teachers/{teacher_id}/lock` | admin | [lock_teacher_account](../../backend/app/api/teachers.py#L148) | Có |
| `POST /admin/teachers/{teacher_id}/unlock` | admin | [unlock_teacher_account](../../backend/app/api/teachers.py#L168) | Có |
