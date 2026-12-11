# Suite hồi quy SQLite

Mỗi ID là một phương thức pytest/unittest được collect. Khi một phương thức có subtest lỗi, toàn phương thức mang FAIL. Skip do yêu cầu PostgreSQL mang BLOCKED. Fixture gốc của từng lớp quy định vai trò, tiền điều kiện và dữ liệu riêng. Liên kết mỗi dòng mở đúng phần thiết lập bước và các assertion mong đợi. Các ID này độc lập với các ca E2E trong sổ QA. [Bằng chứng từ JUnit đã rút gọn](evidence/pytest-methods.json)

| File | PASS | FAIL | BLOCKED |
|---|---:|---:|---:|
| test_admin_staff.py | 1 | 8 | 1 |
| test_attendance.py | 0 | 9 | 0 |
| test_class_capacity_teacher_rules.py | 0 | 57 | 11 |
| test_class_sessions.py | 0 | 8 | 0 |
| test_classes.py | 0 | 17 | 0 |
| test_courses.py | 3 | 10 | 0 |
| test_database_config.py | 12 | 0 | 0 |
| test_learning_progress.py | 0 | 4 | 0 |
| test_learning_results.py | 0 | 8 | 0 |
| test_legacy_session_api.py | 1 | 21 | 2 |
| test_postgres_guard.py | 7 | 0 | 0 |
| test_preferred_room_rules.py | 0 | 40 | 12 |
| test_registrations.py | 0 | 15 | 0 |
| test_rooms.py | 0 | 17 | 0 |
| test_scheduling.py | 0 | 8 | 0 |
| test_scheduling_foundation.py | 5 | 9 | 9 |
| test_scheduling_rules.py | 0 | 41 | 4 |
| test_seed_demo.py | 17 | 12 | 0 |
| test_session_lifecycle.py | 0 | 7 | 0 |
| test_session_policy.py | 2 | 0 | 0 |
| test_session_room_changes.py | 0 | 37 | 9 |
| test_teacher_assignments.py | 0 | 14 | 0 |

## test_admin_staff

| ID | Role / fixture | Chức năng, bước và kỳ vọng trong source | Thực tế | Trạng thái |
|---|---|---|---|---|
| UT-001 | theo setUp / StaffApprovalTests | [test_approval_persists_audit_and_removes_from_pending](../../backend/tests/test_admin_staff.py#L119) | HTTP 401, assertion đòi 200. | FAIL |
| UT-002 | theo setUp / StaffApprovalTests | [test_authentication_errors](../../backend/tests/test_admin_staff.py#L136) | Hoàn thành các assertion. | PASS |
| UT-003 | admin / StaffApprovalTests | [test_concurrent_approval_on_postgres](../../backend/tests/test_admin_staff.py#L242) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-004 | student / StaffApprovalTests | [test_current_database_role_and_status_override_token_claims](../../backend/tests/test_admin_staff.py#L172) | HTTP 401, assertion đòi 403. | FAIL |
| UT-005 | admin / StaffApprovalTests | [test_duplicate_approval_does_not_overwrite_audit](../../backend/tests/test_admin_staff.py#L206) | HTTP 401, assertion đòi 409. | FAIL |
| UT-006 | admin, consultant, student, teacher / StaffApprovalTests | [test_ineligible_targets_are_unchanged](../../backend/tests/test_admin_staff.py#L190) | HTTP 401, assertion đòi 409. | FAIL |
| UT-007 | theo setUp / StaffApprovalTests | [test_missing_and_malformed_ids](../../backend/tests/test_admin_staff.py#L185) | HTTP 401, assertion đòi 404. | FAIL |
| UT-008 | admin, consultant, student, teacher / StaffApprovalTests | [test_only_active_admin_is_allowed](../../backend/tests/test_admin_staff.py#L160) | HTTP 401, assertion đòi 403. | FAIL |
| UT-009 | admin, consultant, student, teacher / StaffApprovalTests | [test_pending_filters_roles_status_and_orders](../../backend/tests/test_admin_staff.py#L104) | HTTP 401, assertion đòi 200. | FAIL |
| UT-010 | consultant, teacher / StaffApprovalTests | [test_register_approve_login_profile](../../backend/tests/test_admin_staff.py#L215) | HTTP 401, assertion đòi 200. | FAIL |

## test_attendance

| ID | Role / fixture | Chức năng, bước và kỳ vọng trong source | Thực tế | Trạng thái |
|---|---|---|---|---|
| UT-011 | student / AttendanceTests | [test_batch_is_atomic_and_rejects_duplicates](../../backend/tests/test_attendance.py#L189) | HTTP 401, assertion đòi 201. | FAIL |
| UT-012 | theo setUp / AttendanceTests | [test_cancelled_enrollment_keeps_past_history_not_future_roster](../../backend/tests/test_attendance.py#L285) | HTTP 401, assertion đòi 201. | FAIL |
| UT-013 | theo setUp / AttendanceTests | [test_concurrent_duplicate_insert_postgres](../../backend/tests/test_attendance.py#L340) | HTTP 401, assertion đòi 201. | FAIL |
| UT-014 | theo setUp / AttendanceTests | [test_database_unique_constraint_and_migration](../../backend/tests/test_attendance.py#L307) | HTTP 401, assertion đòi 201. | FAIL |
| UT-015 | consultant, student, teacher / AttendanceTests | [test_rbac_ownership_history_filters_and_statistics](../../backend/tests/test_attendance.py#L245) | HTTP 401, assertion đòi 201. | FAIL |
| UT-016 | student / AttendanceTests | [test_rejects_wrong_student_cancelled_and_future_sessions](../../backend/tests/test_attendance.py#L213) | HTTP 401, assertion đòi 201. | FAIL |
| UT-017 | theo setUp / AttendanceTests | [test_roster_single_mark_update_and_admin_correction](../../backend/tests/test_attendance.py#L100) | HTTP 401, assertion đòi 201. | FAIL |
| UT-018 | teacher / AttendanceTests | [test_teacher_corrects_confirmed_session_without_changing_completion_or_scores](../../backend/tests/test_attendance.py#L142) | HTTP 401, assertion đòi 201. | FAIL |
| UT-019 | theo setUp / AttendanceTests | [test_teacher_marks_during_session](../../backend/tests/test_attendance.py#L132) | HTTP 401, assertion đòi 201. | FAIL |

## test_class_capacity_teacher_rules

| ID | Role / fixture | Chức năng, bước và kỳ vọng trong source | Thực tế | Trạng thái |
|---|---|---|---|---|
| UT-020 | theo setUp / ClassCapacityTests | [test_cancelled_and_completed_sessions_are_ignored](../../backend/tests/test_class_capacity_teacher_rules.py#L141) | HTTP 401, assertion đòi 201. | FAIL |
| UT-021 | theo setUp / ClassCapacityTests | [test_capacity_equal_to_the_new_limit_is_enough](../../backend/tests/test_class_capacity_teacher_rules.py#L122) | HTTP 401, assertion đòi 201. | FAIL |
| UT-022 | theo setUp / ClassCapacityTests | [test_decrease_is_not_blocked_by_a_small_room](../../backend/tests/test_class_capacity_teacher_rules.py#L127) | HTTP 401, assertion đòi 201. | FAIL |
| UT-023 | theo setUp / ClassCapacityTests | [test_edit_without_increase_is_not_blocked_by_old_data](../../backend/tests/test_class_capacity_teacher_rules.py#L134) | HTTP 401, assertion đòi 201. | FAIL |
| UT-024 | theo setUp / ClassCapacityTests | [test_every_small_room_is_named](../../backend/tests/test_class_capacity_teacher_rules.py#L114) | HTTP 401, assertion đòi 201. | FAIL |
| UT-025 | theo setUp / ClassCapacityTests | [test_increase_is_allowed_when_every_scheduled_room_fits](../../backend/tests/test_class_capacity_teacher_rules.py#L96) | HTTP 401, assertion đòi 201. | FAIL |
| UT-026 | theo setUp / ClassCapacityTests | [test_increase_succeeds_after_moving_the_session](../../backend/tests/test_class_capacity_teacher_rules.py#L161) | HTTP 401, assertion đòi 201. | FAIL |
| UT-027 | theo setUp / ClassCapacityTests | [test_one_small_room_rejects_the_increase_without_saving](../../backend/tests/test_class_capacity_teacher_rules.py#L104) | HTTP 401, assertion đòi 201. | FAIL |
| UT-028 | theo setUp / ClassCapacityTests | [test_overdue_scheduled_session_is_still_checked](../../backend/tests/test_class_capacity_teacher_rules.py#L148) | HTTP 401, assertion đòi 201. | FAIL |
| UT-029 | theo setUp / ClassCapacityTests | [test_real_session_room_decides_not_the_preferred_room](../../backend/tests/test_class_capacity_teacher_rules.py#L169) | HTTP 401, assertion đòi 201. | FAIL |
| UT-030 | theo setUp / ClassCapacityTests | [test_room_capacity_is_read_again_when_locked](../../backend/tests/test_class_capacity_teacher_rules.py#L193) | HTTP 401, assertion đòi 201. | FAIL |
| UT-031 | theo setUp / ClassCapacityTests | [test_rooms_are_locked_in_ascending_order](../../backend/tests/test_class_capacity_teacher_rules.py#L177) | HTTP 401, assertion đòi 201. | FAIL |
| UT-032 | theo setUp / ClassCapacityTests | [test_scheduled_makeup_session_is_checked](../../backend/tests/test_class_capacity_teacher_rules.py#L154) | HTTP 401, assertion đòi 201. | FAIL |
| UT-033 | theo setUp / ClassDateRangeTests | [test_cancelled_and_completed_sessions_do_not_block](../../backend/tests/test_class_capacity_teacher_rules.py#L246) | HTTP 401, assertion đòi 201. | FAIL |
| UT-034 | theo setUp / ClassDateRangeTests | [test_first_range_must_contain_scheduled_sessions](../../backend/tests/test_class_capacity_teacher_rules.py#L285) | HTTP 401, assertion đòi 201. | FAIL |
| UT-035 | theo setUp / ClassDateRangeTests | [test_makeup_session_may_stay_outside](../../backend/tests/test_class_capacity_teacher_rules.py#L239) | HTTP 401, assertion đòi 201. | FAIL |
| UT-036 | theo setUp / ClassDateRangeTests | [test_merged_dates_must_stay_in_order](../../backend/tests/test_class_capacity_teacher_rules.py#L306) | HTTP 401, assertion đòi 201. | FAIL |
| UT-037 | theo setUp / ClassDateRangeTests | [test_old_outside_session_does_not_allow_new_sessions_outside](../../backend/tests/test_class_capacity_teacher_rules.py#L260) | HTTP 401, assertion đòi 201. | FAIL |
| UT-038 | theo setUp / ClassDateRangeTests | [test_old_outside_session_does_not_bypass_the_teacher_rule](../../backend/tests/test_class_capacity_teacher_rules.py#L277) | HTTP 401, assertion đòi 201. | FAIL |
| UT-039 | theo setUp / ClassDateRangeTests | [test_old_outside_session_does_not_protect_a_valid_session_from_the_rule](../../backend/tests/test_class_capacity_teacher_rules.py#L267) | HTTP 401, assertion đòi 201. | FAIL |
| UT-040 | theo setUp / ClassDateRangeTests | [test_old_session_already_outside_is_not_forced_to_become_valid](../../backend/tests/test_class_capacity_teacher_rules.py#L253) | HTTP 401, assertion đòi 201. | FAIL |
| UT-041 | theo setUp / ClassDateRangeTests | [test_omitted_dates_keep_the_current_range](../../backend/tests/test_class_capacity_teacher_rules.py#L291) | HTTP 401, assertion đòi 201. | FAIL |
| UT-042 | theo setUp / ClassDateRangeTests | [test_one_omitted_date_keeps_its_stored_value](../../backend/tests/test_class_capacity_teacher_rules.py#L299) | HTTP 401, assertion đòi 201. | FAIL |
| UT-043 | theo setUp / ClassDateRangeTests | [test_overdue_scheduled_session_is_protected](../../backend/tests/test_class_capacity_teacher_rules.py#L233) | HTTP 401, assertion đòi 201. | FAIL |
| UT-044 | theo setUp / ClassDateRangeTests | [test_progress_and_session_target_are_unchanged](../../backend/tests/test_class_capacity_teacher_rules.py#L319) | HTTP 401, assertion đòi 201. | FAIL |
| UT-045 | theo setUp / ClassDateRangeTests | [test_range_can_be_extended_while_sessions_are_scheduled](../../backend/tests/test_class_capacity_teacher_rules.py#L210) | HTTP 401, assertion đòi 201. | FAIL |
| UT-046 | theo setUp / ClassDateRangeTests | [test_range_can_shrink_when_scheduled_sessions_stay_inside](../../backend/tests/test_class_capacity_teacher_rules.py#L220) | HTTP 401, assertion đòi 201. | FAIL |
| UT-047 | theo setUp / ClassDateRangeTests | [test_range_cannot_leave_a_regular_session_outside](../../backend/tests/test_class_capacity_teacher_rules.py#L225) | HTTP 401, assertion đòi 201. | FAIL |
| UT-048 | theo setUp / ClassDateRangeTests | [test_timetable_change_is_still_blocked_by_scheduled_sessions](../../backend/tests/test_class_capacity_teacher_rules.py#L313) | HTTP 401, assertion đòi 201. | FAIL |
| UT-049 | theo setUp / ClassDateRemovalTests | [test_both_dates_cannot_be_removed_with_a_scheduled_session](../../backend/tests/test_class_capacity_teacher_rules.py#L346) | HTTP 401, assertion đòi 201. | FAIL |
| UT-050 | theo setUp / ClassDateRemovalTests | [test_class_without_dates_cannot_receive_only_one_date](../../backend/tests/test_class_capacity_teacher_rules.py#L388) | HTTP 401, assertion đòi 201. | FAIL |
| UT-051 | theo setUp / ClassDateRemovalTests | [test_class_without_dates_keeps_scheduling_and_receives_no_dates](../../backend/tests/test_class_capacity_teacher_rules.py#L398) | HTTP 401, assertion đòi 201. | FAIL |
| UT-052 | theo setUp / ClassDateRemovalTests | [test_dates_can_be_removed_without_scheduled_sessions](../../backend/tests/test_class_capacity_teacher_rules.py#L375) | HTTP 401, assertion đòi 201. | FAIL |
| UT-053 | theo setUp / ClassDateRemovalTests | [test_end_date_cannot_be_removed_with_a_scheduled_session](../../backend/tests/test_class_capacity_teacher_rules.py#L342) | HTTP 401, assertion đòi 201. | FAIL |
| UT-054 | theo setUp / ClassDateRemovalTests | [test_finished_sessions_do_not_block_removal](../../backend/tests/test_class_capacity_teacher_rules.py#L367) | HTTP 401, assertion đòi 201. | FAIL |
| UT-055 | theo setUp / ClassDateRemovalTests | [test_new_class_still_needs_both_dates](../../backend/tests/test_class_capacity_teacher_rules.py#L393) | HTTP 401, assertion đòi 201. | FAIL |
| UT-056 | theo setUp / ClassDateRemovalTests | [test_null_date_with_the_other_field_omitted_is_a_removal](../../backend/tests/test_class_capacity_teacher_rules.py#L350) | HTTP 401, assertion đòi 201. | FAIL |
| UT-057 | theo setUp / ClassDateRemovalTests | [test_one_date_alone_is_rejected_without_scheduled_sessions](../../backend/tests/test_class_capacity_teacher_rules.py#L380) | HTTP 401, assertion đòi 201. | FAIL |
| UT-058 | theo setUp / ClassDateRemovalTests | [test_overdue_scheduled_session_blocks_removal](../../backend/tests/test_class_capacity_teacher_rules.py#L355) | HTTP 401, assertion đòi 201. | FAIL |
| UT-059 | theo setUp / ClassDateRemovalTests | [test_scheduled_makeup_session_blocks_removal](../../backend/tests/test_class_capacity_teacher_rules.py#L360) | HTTP 401, assertion đòi 201. | FAIL |
| UT-060 | theo setUp / ClassDateRemovalTests | [test_start_date_cannot_be_removed_with_a_scheduled_session](../../backend/tests/test_class_capacity_teacher_rules.py#L338) | HTTP 401, assertion đòi 201. | FAIL |
| UT-061 | teacher / TeacherScheduleConflictTests | [test_another_teacher_can_take_the_overlapping_class](../../backend/tests/test_class_capacity_teacher_rules.py#L435) | HTTP 401, assertion đòi 201. | FAIL |
| UT-062 | theo setUp / TeacherScheduleConflictTests | [test_cancelled_assignment_and_completed_class_do_not_conflict](../../backend/tests/test_class_capacity_teacher_rules.py#L452) | HTTP 401, assertion đòi 201. | FAIL |
| UT-063 | teacher / TeacherScheduleConflictTests | [test_changing_to_a_busy_teacher_keeps_the_current_assignment](../../backend/tests/test_class_capacity_teacher_rules.py#L463) | HTTP 401, assertion đòi 201. | FAIL |
| UT-064 | teacher / TeacherScheduleConflictTests | [test_changing_to_a_free_teacher_keeps_history](../../backend/tests/test_class_capacity_teacher_rules.py#L472) | HTTP 401, assertion đòi 201. | FAIL |
| UT-065 | theo setUp / TeacherScheduleConflictTests | [test_date_boundaries_are_inclusive](../../backend/tests/test_class_capacity_teacher_rules.py#L423) | HTTP 401, assertion đòi 201. | FAIL |
| UT-066 | theo setUp / TeacherScheduleConflictTests | [test_date_change_can_resolve_an_old_conflict](../../backend/tests/test_class_capacity_teacher_rules.py#L505) | HTTP 401, assertion đòi 201. | FAIL |
| UT-067 | theo setUp / TeacherScheduleConflictTests | [test_date_change_cannot_create_a_teacher_conflict](../../backend/tests/test_class_capacity_teacher_rules.py#L491) | HTTP 401, assertion đòi 201. | FAIL |
| UT-068 | theo setUp / TeacherScheduleConflictTests | [test_date_change_cannot_keep_an_old_conflict](../../backend/tests/test_class_capacity_teacher_rules.py#L511) | HTTP 401, assertion đòi 201. | FAIL |
| UT-069 | theo setUp / TeacherScheduleConflictTests | [test_date_change_without_a_teacher_is_not_checked](../../backend/tests/test_class_capacity_teacher_rules.py#L523) | HTTP 401, assertion đòi 201. | FAIL |
| UT-070 | teacher / TeacherScheduleConflictTests | [test_missing_dates_are_treated_as_a_possible_conflict](../../backend/tests/test_class_capacity_teacher_rules.py#L439) | HTTP 401, assertion đòi 201. | FAIL |
| UT-071 | theo setUp / TeacherScheduleConflictTests | [test_missing_dates_do_not_matter_for_a_different_timetable](../../backend/tests/test_class_capacity_teacher_rules.py#L448) | HTTP 401, assertion đòi 201. | FAIL |
| UT-072 | theo setUp / TeacherScheduleConflictTests | [test_other_shift_or_pattern_can_share_a_teacher](../../backend/tests/test_class_capacity_teacher_rules.py#L430) | HTTP 401, assertion đòi 201. | FAIL |
| UT-073 | theo setUp / TeacherScheduleConflictTests | [test_overlapping_classes_cannot_share_a_teacher](../../backend/tests/test_class_capacity_teacher_rules.py#L415) | HTTP 401, assertion đòi 201. | FAIL |
| UT-074 | theo setUp / TeacherScheduleConflictTests | [test_removing_dates_cannot_hide_a_teacher_conflict](../../backend/tests/test_class_capacity_teacher_rules.py#L499) | HTTP 401, assertion đòi 201. | FAIL |
| UT-075 | theo setUp / TeacherScheduleConflictTests | [test_saving_the_same_teacher_ignores_an_old_conflict](../../backend/tests/test_class_capacity_teacher_rules.py#L482) | HTTP 401, assertion đòi 201. | FAIL |
| UT-076 | theo setUp / TeacherScheduleConflictTests | [test_unrelated_edit_is_not_blocked_by_an_old_conflict](../../backend/tests/test_class_capacity_teacher_rules.py#L517) | HTTP 401, assertion đòi 201. | FAIL |
| UT-077 | theo setUp / ClassRulesPostgresTests | [test_date_change_and_assignment_cannot_both_win_postgres](../../backend/tests/test_class_capacity_teacher_rules.py#L601) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-078 | theo setUp / ClassRulesPostgresTests | [test_date_removal_and_booking_leave_a_consistent_class_postgres](../../backend/tests/test_class_capacity_teacher_rules.py#L686) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-079 | theo setUp / ClassRulesPostgresTests | [test_date_removal_sees_a_session_committed_while_waiting_postgres](../../backend/tests/test_class_capacity_teacher_rules.py#L663) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-080 | theo setUp / ClassRulesPostgresTests | [test_increase_and_capacity_reduction_cannot_both_win_postgres](../../backend/tests/test_class_capacity_teacher_rules.py#L570) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-081 | theo setUp / ClassRulesPostgresTests | [test_increase_and_new_booking_cannot_both_win_postgres](../../backend/tests/test_class_capacity_teacher_rules.py#L593) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-082 | theo setUp / ClassRulesPostgresTests | [test_increase_and_room_change_cannot_both_win_postgres](../../backend/tests/test_class_capacity_teacher_rules.py#L583) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-083 | theo setUp / ClassRulesPostgresTests | [test_increases_sharing_rooms_do_not_deadlock_postgres](../../backend/tests/test_class_capacity_teacher_rules.py#L618) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-084 | theo setUp / ClassRulesPostgresTests | [test_lock_timeout_returns_safe_busy_error_postgres](../../backend/tests/test_class_capacity_teacher_rules.py#L650) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-085 | theo setUp / ClassRulesPostgresTests | [test_two_admins_cannot_give_one_teacher_overlapping_classes_postgres](../../backend/tests/test_class_capacity_teacher_rules.py#L562) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-086 | theo setUp / ClassRulesPostgresTests | [test_two_date_changes_cannot_create_a_conflict_postgres](../../backend/tests/test_class_capacity_teacher_rules.py#L609) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-087 | theo setUp / ClassRulesPostgresTests | [test_waiting_increase_uses_capacity_committed_by_lock_holder_postgres](../../backend/tests/test_class_capacity_teacher_rules.py#L630) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |

## test_class_sessions

| ID | Role / fixture | Chức năng, bước và kỳ vọng trong source | Thực tế | Trạng thái |
|---|---|---|---|---|
| UT-088 | consultant, student, teacher / ClassSessionTests | [test_admin_teacher_student_visibility_and_rbac](../../backend/tests/test_class_sessions.py#L139) | HTTP 401, assertion đòi 201. | FAIL |
| UT-089 | theo setUp / ClassSessionTests | [test_concurrent_create_same_slot_postgres](../../backend/tests/test_class_sessions.py#L240) | HTTP 401, assertion đòi 201. | FAIL |
| UT-090 | theo setUp / ClassSessionTests | [test_create_validate_status_and_preserve_history](../../backend/tests/test_class_sessions.py#L78) | HTTP 401, assertion đòi 201. | FAIL |
| UT-091 | theo setUp / ClassSessionTests | [test_database_constraints_and_migration_shape](../../backend/tests/test_class_sessions.py#L220) | HTTP 401, assertion đòi 201. | FAIL |
| UT-092 | theo setUp / ClassSessionTests | [test_generate_is_idempotent_and_uses_class_pattern](../../backend/tests/test_class_sessions.py#L101) | HTTP 401, assertion đòi 201. | FAIL |
| UT-093 | theo setUp / ClassSessionTests | [test_migration_upgrade_downgrade_on_empty_temporary_database](../../backend/tests/test_class_sessions.py#L255) | HTTP 401, assertion đòi 201. | FAIL |
| UT-094 | theo setUp / ClassSessionTests | [test_requires_dates_active_assignment_room_and_valid_input](../../backend/tests/test_class_sessions.py#L121) | HTTP 401, assertion đòi 201. | FAIL |
| UT-095 | student, teacher / ClassSessionTests | [test_scheduled_sessions_protect_source_schedule](../../backend/tests/test_class_sessions.py#L177) | HTTP 401, assertion đòi 201. | FAIL |

## test_classes

| ID | Role / fixture | Chức năng, bước và kỳ vọng trong source | Thực tế | Trạng thái |
|---|---|---|---|---|
| UT-096 | admin, consultant, student, teacher / ClassTests | [test_all_endpoints_require_active_admin](../../backend/tests/test_classes.py#L164) | HTTP 401, assertion đòi 201. | FAIL |
| UT-097 | theo setUp / ClassTests | [test_class_migration_downgrade_upgrade_in_temporary_database](../../backend/tests/test_classes.py#L201) | HTTP 401, assertion đòi 201. | FAIL |
| UT-098 | theo setUp / ClassTests | [test_concurrent_start_and_delete_on_postgres](../../backend/tests/test_classes.py#L214) | HTTP 401, assertion đòi 201. | FAIL |
| UT-099 | theo setUp / ClassTests | [test_concurrent_start_requests_on_postgres](../../backend/tests/test_classes.py#L312) | HTTP 401, assertion đòi 201. | FAIL |
| UT-100 | theo setUp / ClassTests | [test_crud_pending_and_course_change](../../backend/tests/test_classes.py#L46) | HTTP 401, assertion đòi 201. | FAIL |
| UT-101 | theo setUp / ClassTests | [test_database_fk_constraints_and_migration_columns](../../backend/tests/test_classes.py#L177) | HTTP 401, assertion đòi 201. | FAIL |
| UT-102 | theo setUp / ClassTests | [test_database_write_errors_are_sanitized_and_rolled_back](../../backend/tests/test_classes.py#L192) | HTTP 401, assertion đòi 201. | FAIL |
| UT-103 | theo setUp / ClassTests | [test_inactive_deleted_and_missing_courses](../../backend/tests/test_classes.py#L88) | HTTP 401, assertion đòi 201. | FAIL |
| UT-104 | theo setUp / ClassTests | [test_missing_ids_and_invalid_queries](../../backend/tests/test_classes.py#L155) | HTTP 401, assertion đòi 201. | FAIL |
| UT-105 | theo setUp / ClassTests | [test_search_filter_sort_pagination](../../backend/tests/test_classes.py#L127) | HTTP 401, assertion đòi 201. | FAIL |
| UT-106 | consultant, student, teacher / ClassTests | [test_start_checks_updated_minimum_and_admin_permission](../../backend/tests/test_classes.py#L302) | HTTP 401, assertion đòi 201. | FAIL |
| UT-107 | theo setUp / ClassTests | [test_start_rejects_insufficient_active_enrollments_without_mutating_class](../../backend/tests/test_classes.py#L231) | HTTP 401, assertion đòi 201. | FAIL |
| UT-108 | student, teacher / ClassTests | [test_start_requires_effective_assignment_and_active_teacher](../../backend/tests/test_classes.py#L253) | HTTP 401, assertion đòi 201. | FAIL |
| UT-109 | theo setUp / ClassTests | [test_start_success_duplicate_rejected_and_normal_ongoing_edit_preserved](../../backend/tests/test_classes.py#L281) | HTTP 401, assertion đòi 201. | FAIL |
| UT-110 | theo setUp / ClassTests | [test_start_waits_for_enrollment_and_assignment_cancellations_on_postgres](../../backend/tests/test_classes.py#L326) | HTTP 401, assertion đòi 201. | FAIL |
| UT-111 | theo setUp / ClassTests | [test_status_transitions_and_completed_immutable](../../backend/tests/test_classes.py#L66) | HTTP 401, assertion đòi 201. | FAIL |
| UT-112 | theo setUp / ClassTests | [test_validation](../../backend/tests/test_classes.py#L106) | HTTP 401, assertion đòi 201. | FAIL |

## test_courses

| ID | Role / fixture | Chức năng, bước và kỳ vọng trong source | Thực tế | Trạng thái |
|---|---|---|---|---|
| UT-113 | theo setUp / CourseTests | [test_crud_and_soft_delete_preserves_class_reference](../../backend/tests/test_courses.py#L345) | HTTP 401, assertion đòi 201. | FAIL |
| UT-114 | theo setUp / CourseTests | [test_description_create_read_update_clear_and_old_client_compatibility](../../backend/tests/test_courses.py#L257) | HTTP 401, assertion đòi 201. | FAIL |
| UT-115 | theo setUp / CourseTests | [test_description_limits_unicode_types_and_no_silent_truncation](../../backend/tests/test_courses.py#L283) | HTTP 401, assertion đòi 201. | FAIL |
| UT-116 | theo setUp / CourseTests | [test_description_migration_preserves_legacy_data_and_rejects_lossy_downgrade](../../backend/tests/test_courses.py#L314) | HTTP 401, assertion đòi 201. | FAIL |
| UT-117 | theo setUp / CourseTests | [test_description_update_preserves_course_fields_and_linked_class_snapshots](../../backend/tests/test_courses.py#L296) | HTTP 401, assertion đòi 201. | FAIL |
| UT-118 | admin, consultant, student, teacher / CourseTests | [test_every_endpoint_requires_active_admin](../../backend/tests/test_courses.py#L475) | HTTP 401, assertion đòi 201. | FAIL |
| UT-119 | theo setUp / CourseTests | [test_legacy_course_without_outcome_configuration_remains_readable](../../backend/tests/test_courses.py#L451) | HTTP 401, assertion đòi 200. | FAIL |
| UT-120 | theo setUp / CourseTests | [test_migration_columns_and_database_constraints](../../backend/tests/test_courses.py#L489) | Hoàn thành các assertion. | PASS |
| UT-121 | theo setUp / CourseTests | [test_migration_downgrade_and_upgrade_on_empty_temporary_database](../../backend/tests/test_courses.py#L504) | Hoàn thành các assertion. | PASS |
| UT-122 | theo setUp / CourseTests | [test_outcome_migration_preserves_legacy_nulls_and_downgrades](../../backend/tests/test_courses.py#L517) | Hoàn thành các assertion. | PASS |
| UT-123 | theo setUp / CourseTests | [test_query_validation_and_missing_ids](../../backend/tests/test_courses.py#L466) | HTTP 401, assertion đòi 422. | FAIL |
| UT-124 | theo setUp / CourseTests | [test_search_status_pagination_and_literal_wildcards](../../backend/tests/test_courses.py#L380) | HTTP 401, assertion đòi 201. | FAIL |
| UT-125 | theo setUp / CourseTests | [test_validation_for_create_and_update](../../backend/tests/test_courses.py#L429) | HTTP 401, assertion đòi 201. | FAIL |

## test_database_config

| ID | Role / fixture | Chức năng, bước và kỳ vọng trong source | Thực tế | Trạng thái |
|---|---|---|---|---|
| UT-126 | hạ tầng / thuần / DatabaseConfigTests | [test_application_engine_cannot_connect_to_demo_during_pytest](../../backend/tests/test_database_config.py#L98) | Hoàn thành các assertion. | PASS |
| UT-127 | hạ tầng / thuần / DatabaseConfigTests | [test_bad_credentials_stop_startup_without_exposing_password](../../backend/tests/test_database_config.py#L84) | Hoàn thành các assertion. | PASS |
| UT-128 | hạ tầng / thuần / DatabaseConfigTests | [test_connected_identity_must_match](../../backend/tests/test_database_config.py#L90) | Hoàn thành các assertion. | PASS |
| UT-129 | hạ tầng / thuần / DatabaseConfigTests | [test_connection_guard_only_accepts_isolated_test_database](../../backend/tests/test_database_config.py#L103) | Hoàn thành các assertion. | PASS |
| UT-130 | hạ tầng / thuần / DatabaseConfigTests | [test_demo_mode_never_falls_back_to_the_primary_database](../../backend/tests/test_database_config.py#L40) | Hoàn thành các assertion. | PASS |
| UT-131 | hạ tầng / thuần / DatabaseConfigTests | [test_direct_start_reads_demo_file_without_shell_variables](../../backend/tests/test_database_config.py#L22) | Hoàn thành các assertion. | PASS |
| UT-132 | hạ tầng / thuần / DatabaseConfigTests | [test_log_description_masks_the_password](../../backend/tests/test_database_config.py#L75) | Hoàn thành các assertion. | PASS |
| UT-133 | hạ tầng / thuần / DatabaseConfigTests | [test_missing_demo_file_never_uses_old_db_password](../../backend/tests/test_database_config.py#L30) | Hoàn thành các assertion. | PASS |
| UT-134 | hạ tầng / thuần / DatabaseConfigTests | [test_primary_reference_has_no_password](../../backend/tests/test_database_config.py#L81) | Hoàn thành các assertion. | PASS |
| UT-135 | hạ tầng / thuần / DatabaseConfigTests | [test_unknown_mode_is_refused](../../backend/tests/test_database_config.py#L46) | Hoàn thành các assertion. | PASS |
| UT-136 | hạ tầng / thuần / DatabaseConfigTests | [test_unsafe_demo_urls_are_refused](../../backend/tests/test_database_config.py#L50) | Hoàn thành các assertion. | PASS |
| UT-137 | hạ tầng / thuần / DatabaseConfigTests | [test_verified_demo_database_is_used](../../backend/tests/test_database_config.py#L34) | Hoàn thành các assertion. | PASS |

## test_learning_progress

| ID | Role / fixture | Chức năng, bước và kỳ vọng trong source | Thực tế | Trạng thái |
|---|---|---|---|---|
| UT-138 | theo setUp / LearningProgressTests | [test_class_progress_statistics_search_filters_and_pagination](../../backend/tests/test_learning_progress.py#L137) | HTTP 401, assertion đòi 201. | FAIL |
| UT-139 | theo setUp / LearningProgressTests | [test_empty_class_has_null_average_and_zero_statistics](../../backend/tests/test_learning_progress.py#L177) | HTTP 401, assertion đòi 201. | FAIL |
| UT-140 | consultant, teacher / LearningProgressTests | [test_rbac_teacher_scope_student_ownership_and_missing](../../backend/tests/test_learning_progress.py#L189) | HTTP 401, assertion đòi 201. | FAIL |
| UT-141 | theo setUp / LearningProgressTests | [test_student_progress_complete_missing_zero_and_unmarked](../../backend/tests/test_learning_progress.py#L104) | HTTP 401, assertion đòi 201. | FAIL |

## test_learning_results

| ID | Role / fixture | Chức năng, bước và kỳ vọng trong source | Thực tế | Trạng thái |
|---|---|---|---|---|
| UT-142 | student / LearningResultTests | [test_backend_course_outcome_and_completed_class_threshold_snapshot](../../backend/tests/test_learning_results.py#L122) | HTTP 401, assertion đòi 201. | FAIL |
| UT-143 | student / LearningResultTests | [test_batch_atomic_update_and_duplicate_validation](../../backend/tests/test_learning_results.py#L182) | HTTP 401, assertion đòi 201. | FAIL |
| UT-144 | student / LearningResultTests | [test_cancelled_enrollment_and_completed_class_preserve_admin_history](../../backend/tests/test_learning_results.py#L246) | HTTP 401, assertion đòi 201. | FAIL |
| UT-145 | theo setUp / LearningResultTests | [test_concurrent_partial_updates_no_lost_update_postgres](../../backend/tests/test_learning_results.py#L317) | HTTP 401, assertion đòi 201. | FAIL |
| UT-146 | theo setUp / LearningResultTests | [test_database_constraints_and_migration](../../backend/tests/test_learning_results.py#L274) | HTTP 401, assertion đòi 201. | FAIL |
| UT-147 | theo setUp / LearningResultTests | [test_patch_tri_state_boundaries_decimals_and_average](../../backend/tests/test_learning_results.py#L100) | HTTP 401, assertion đòi 201. | FAIL |
| UT-148 | consultant, student, teacher / LearningResultTests | [test_rbac_roster_student_ownership_and_filters](../../backend/tests/test_learning_results.py#L211) | HTTP 401, assertion đòi 201. | FAIL |
| UT-149 | theo setUp / LearningResultTests | [test_validation_scores_comment_and_immutable_identity](../../backend/tests/test_learning_results.py#L166) | HTTP 401, assertion đòi 201. | FAIL |

## test_legacy_session_api

| ID | Role / fixture | Chức năng, bước và kỳ vọng trong source | Thực tế | Trạng thái |
|---|---|---|---|---|
| UT-150 | theo setUp / LegacyTimeRuleTests | [test_create_accepts_the_last_minute_before_the_slot](../../backend/tests/test_legacy_session_api.py#L48) | HTTP 401, assertion đòi 201. | FAIL |
| UT-151 | theo setUp / LegacyTimeRuleTests | [test_create_rejects_a_slot_that_already_started](../../backend/tests/test_legacy_session_api.py#L42) | HTTP 401, assertion đòi 201. | FAIL |
| UT-152 | theo setUp / LegacyTimeRuleTests | [test_generate_after_the_last_day_is_not_a_success](../../backend/tests/test_legacy_session_api.py#L95) | HTTP 401, assertion đòi 201. | FAIL |
| UT-153 | theo setUp / LegacyTimeRuleTests | [test_generate_checks_every_remaining_day_before_saving](../../backend/tests/test_legacy_session_api.py#L88) | HTTP 401, assertion đòi 201. | FAIL |
| UT-154 | theo setUp / LegacyTimeRuleTests | [test_generate_counts_only_future_days_against_the_target](../../backend/tests/test_legacy_session_api.py#L75) | HTTP 401, assertion đòi 201. | FAIL |
| UT-155 | theo setUp / LegacyTimeRuleTests | [test_generate_does_not_report_scheduled_days_as_skipped](../../backend/tests/test_legacy_session_api.py#L68) | HTTP 401, assertion đòi 201. | FAIL |
| UT-156 | theo setUp / LegacyTimeRuleTests | [test_generate_never_exceeds_the_target_after_skipping](../../backend/tests/test_legacy_session_api.py#L82) | HTTP 401, assertion đòi 201. | FAIL |
| UT-157 | theo setUp / LegacyTimeRuleTests | [test_generate_reports_no_skipped_days_before_the_class_starts](../../backend/tests/test_legacy_session_api.py#L63) | HTTP 401, assertion đòi 201. | FAIL |
| UT-158 | theo setUp / LegacyTimeRuleTests | [test_generate_reports_the_days_it_skipped](../../backend/tests/test_legacy_session_api.py#L53) | HTTP 401, assertion đòi 201. | FAIL |
| UT-159 | theo setUp / LegacyTimeRuleTests | [test_generate_with_every_day_scheduled_is_not_a_success](../../backend/tests/test_legacy_session_api.py#L101) | HTTP 401, assertion đòi 201. | FAIL |
| UT-160 | theo setUp / LegacyPlacementRuleTests | [test_busy_preferred_room_is_rejected_for_that_slot_only](../../backend/tests/test_legacy_session_api.py#L137) | HTTP 401, assertion đòi 201. | FAIL |
| UT-161 | theo setUp / LegacyPlacementRuleTests | [test_busy_teacher_is_rejected](../../backend/tests/test_legacy_session_api.py#L143) | HTTP 401, assertion đòi 201. | FAIL |
| UT-162 | theo setUp / LegacyPlacementRuleTests | [test_class_without_a_preferred_room_is_sent_to_weekly_scheduling](../../backend/tests/test_legacy_session_api.py#L159) | HTTP 401, assertion đòi 201. | FAIL |
| UT-163 | theo setUp / LegacyPlacementRuleTests | [test_class_without_a_teacher_is_rejected](../../backend/tests/test_legacy_session_api.py#L150) | HTTP 401, assertion đòi 201. | FAIL |
| UT-164 | theo setUp / LegacyPlacementRuleTests | [test_completed_class_is_rejected](../../backend/tests/test_legacy_session_api.py#L114) | HTTP 401, assertion đòi 201. | FAIL |
| UT-165 | theo setUp / LegacyPlacementRuleTests | [test_inactive_preferred_room_is_rejected](../../backend/tests/test_legacy_session_api.py#L122) | HTTP 401, assertion đòi 201. | FAIL |
| UT-166 | theo setUp / LegacyPlacementRuleTests | [test_preferred_room_only_supplies_the_room_of_a_new_session](../../backend/tests/test_legacy_session_api.py#L164) | HTTP 401, assertion đòi 201. | FAIL |
| UT-167 | theo setUp / LegacyPlacementRuleTests | [test_session_target_is_enforced](../../backend/tests/test_legacy_session_api.py#L154) | HTTP 401, assertion đòi 201. | FAIL |
| UT-168 | theo setUp / LegacyPlacementRuleTests | [test_small_preferred_room_is_rejected](../../backend/tests/test_legacy_session_api.py#L130) | HTTP 401, assertion đòi 201. | FAIL |
| UT-169 | theo setUp / LegacyPlacementRuleTests | [test_timetable_and_date_range_are_enforced](../../backend/tests/test_legacy_session_api.py#L109) | HTTP 401, assertion đòi 201. | FAIL |
| UT-170 | consultant, student, teacher / LegacyFreezeTests | [test_generate_stays_admin_only](../../backend/tests/test_legacy_session_api.py#L186) | HTTP 401, assertion đòi 201. | FAIL |
| UT-171 | theo setUp / LegacyFreezeTests | [test_only_the_two_creation_routes_are_marked_deprecated](../../backend/tests/test_legacy_session_api.py#L178) | Hoàn thành các assertion. | PASS |
| UT-172 | theo setUp / LegacyConcurrencyPostgresTests | [test_legacy_create_and_room_deactivation_cannot_both_win_postgres](../../backend/tests/test_legacy_session_api.py#L222) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-173 | theo setUp / LegacyConcurrencyPostgresTests | [test_legacy_create_and_weekly_booking_cannot_share_a_room_postgres](../../backend/tests/test_legacy_session_api.py#L213) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |

## test_postgres_guard

| ID | Role / fixture | Chức năng, bước và kỳ vọng trong source | Thực tế | Trạng thái |
|---|---|---|---|---|
| UT-174 | hạ tầng / thuần / PostgresGuardTests | [test_accepts_database_on_separate_server](../../backend/tests/test_postgres_guard.py#L18) | Hoàn thành các assertion. | PASS |
| UT-175 | hạ tầng / thuần / PostgresGuardTests | [test_demo_application_url_does_not_unlock_the_primary_server](../../backend/tests/test_postgres_guard.py#L37) | Hoàn thành các assertion. | PASS |
| UT-176 | hạ tầng / thuần / PostgresGuardTests | [test_rejects_any_database_on_primary_server](../../backend/tests/test_postgres_guard.py#L32) | Hoàn thành các assertion. | PASS |
| UT-177 | hạ tầng / thuần / PostgresGuardTests | [test_rejects_database_name_without_test](../../backend/tests/test_postgres_guard.py#L45) | Hoàn thành các assertion. | PASS |
| UT-178 | hạ tầng / thuần / PostgresGuardTests | [test_rejects_demo_port_and_connection_overrides](../../backend/tests/test_postgres_guard.py#L49) | Hoàn thành các assertion. | PASS |
| UT-179 | hạ tầng / thuần / PostgresGuardTests | [test_rejects_primary_database](../../backend/tests/test_postgres_guard.py#L28) | Hoàn thành các assertion. | PASS |
| UT-180 | hạ tầng / thuần / PostgresGuardTests | [test_requires_explicit_url](../../backend/tests/test_postgres_guard.py#L22) | Hoàn thành các assertion. | PASS |

## test_preferred_room_rules

| ID | Role / fixture | Chức năng, bước và kỳ vọng trong source | Thực tế | Trạng thái |
|---|---|---|---|---|
| UT-181 | theo setUp / PreferredRoomBookingTests | [test_one_room_can_serve_both_shifts_of_a_day](../../backend/tests/test_preferred_room_rules.py#L108) | HTTP 401, assertion đòi 201. | FAIL |
| UT-182 | theo setUp / PreferredRoomBookingTests | [test_one_room_cannot_hold_two_sessions_in_one_slot](../../backend/tests/test_preferred_room_rules.py#L99) | HTTP 401, assertion đòi 201. | FAIL |
| UT-183 | theo setUp / PreferredRoomBookingTests | [test_preference_does_not_reserve_a_slot](../../backend/tests/test_preferred_room_rules.py#L83) | HTTP 401, assertion đòi 201. | FAIL |
| UT-184 | theo setUp / PreferredRoomBookingTests | [test_two_classes_with_one_timetable_can_share_a_preference](../../backend/tests/test_preferred_room_rules.py#L91) | HTTP 401, assertion đòi 201. | FAIL |
| UT-185 | theo setUp / PreferredRoomBookingTests | [test_unusable_preference_is_checked_again_when_booking](../../backend/tests/test_preferred_room_rules.py#L117) | HTTP 401, assertion đòi 201. | FAIL |
| UT-186 | theo setUp / PreferredRoomChangeTests | [test_cancelled_preference_cannot_be_replaced](../../backend/tests/test_preferred_room_rules.py#L191) | HTTP 401, assertion đòi 201. | FAIL |
| UT-187 | theo setUp / PreferredRoomChangeTests | [test_cancelling_a_preference_keeps_scheduled_sessions](../../backend/tests/test_preferred_room_rules.py#L148) | HTTP 401, assertion đòi 201. | FAIL |
| UT-188 | theo setUp / PreferredRoomChangeTests | [test_class_has_only_one_current_preference](../../backend/tests/test_preferred_room_rules.py#L188) | HTTP 401, assertion đòi 201. | FAIL |
| UT-189 | theo setUp / PreferredRoomChangeTests | [test_makeup_and_room_change_work_after_replacing_a_preference](../../backend/tests/test_preferred_room_rules.py#L195) | HTTP 401, assertion đòi 201. | FAIL |
| UT-190 | theo setUp / PreferredRoomChangeTests | [test_new_preference_must_be_usable](../../backend/tests/test_preferred_room_rules.py#L182) | HTTP 401, assertion đòi 201. | FAIL |
| UT-191 | theo setUp / PreferredRoomChangeTests | [test_preference_can_move_away_from_an_inactive_room](../../backend/tests/test_preferred_room_rules.py#L177) | HTTP 401, assertion đòi 201. | FAIL |
| UT-192 | theo setUp / PreferredRoomChangeTests | [test_replacements_keep_history_and_one_current_preference](../../backend/tests/test_preferred_room_rules.py#L156) | HTTP 401, assertion đòi 201. | FAIL |
| UT-193 | theo setUp / PreferredRoomChangeTests | [test_replacing_a_preference_keeps_scheduled_sessions](../../backend/tests/test_preferred_room_rules.py#L139) | HTTP 401, assertion đòi 201. | FAIL |
| UT-194 | theo setUp / PreferredRoomChangeTests | [test_saving_the_same_room_changes_nothing](../../backend/tests/test_preferred_room_rules.py#L165) | HTTP 401, assertion đòi 201. | FAIL |
| UT-195 | theo setUp / PreferredRoomChangeTests | [test_saving_the_same_unusable_room_changes_nothing](../../backend/tests/test_preferred_room_rules.py#L170) | HTTP 401, assertion đòi 201. | FAIL |
| UT-196 | theo setUp / RoomManagementTests | [test_capacity_cannot_drop_below_a_scheduled_session](../../backend/tests/test_preferred_room_rules.py#L239) | HTTP 401, assertion đòi 201. | FAIL |
| UT-197 | theo setUp / RoomManagementTests | [test_finished_sessions_do_not_block_deactivation](../../backend/tests/test_preferred_room_rules.py#L217) | HTTP 401, assertion đòi 201. | FAIL |
| UT-198 | theo setUp / RoomManagementTests | [test_finished_sessions_do_not_need_capacity](../../backend/tests/test_preferred_room_rules.py#L266) | HTTP 401, assertion đòi 201. | FAIL |
| UT-199 | theo setUp / RoomManagementTests | [test_inactive_preferred_room_still_cannot_be_deleted](../../backend/tests/test_preferred_room_rules.py#L300) | HTTP 401, assertion đòi 201. | FAIL |
| UT-200 | theo setUp / RoomManagementTests | [test_largest_scheduled_class_decides_the_capacity](../../backend/tests/test_preferred_room_rules.py#L252) | HTTP 401, assertion đòi 201. | FAIL |
| UT-201 | theo setUp / RoomManagementTests | [test_overdue_scheduled_session_blocks_deactivation](../../backend/tests/test_preferred_room_rules.py#L211) | HTTP 401, assertion đòi 201. | FAIL |
| UT-202 | theo setUp / RoomManagementTests | [test_overdue_session_still_needs_its_capacity](../../backend/tests/test_preferred_room_rules.py#L246) | HTTP 401, assertion đòi 201. | FAIL |
| UT-203 | theo setUp / RoomManagementTests | [test_preference_does_not_block_a_capacity_reduction](../../backend/tests/test_preferred_room_rules.py#L259) | HTTP 401, assertion đòi 201. | FAIL |
| UT-204 | theo setUp / RoomManagementTests | [test_reactivated_preference_is_usable_again](../../backend/tests/test_preferred_room_rules.py#L232) | HTTP 401, assertion đòi 201. | FAIL |
| UT-205 | theo setUp / RoomManagementTests | [test_renaming_an_inactive_room_is_not_blocked_by_old_sessions](../../backend/tests/test_preferred_room_rules.py#L279) | HTTP 401, assertion đòi 201. | FAIL |
| UT-206 | theo setUp / RoomManagementTests | [test_renaming_is_not_blocked_by_old_capacity_data](../../backend/tests/test_preferred_room_rules.py#L272) | HTTP 401, assertion đòi 201. | FAIL |
| UT-207 | theo setUp / RoomManagementTests | [test_room_history_still_blocks_deletion](../../backend/tests/test_preferred_room_rules.py#L288) | HTTP 401, assertion đòi 201. | FAIL |
| UT-208 | theo setUp / RoomManagementTests | [test_room_with_a_scheduled_session_cannot_be_deactivated](../../backend/tests/test_preferred_room_rules.py#L205) | HTTP 401, assertion đòi 201. | FAIL |
| UT-209 | theo setUp / RoomManagementTests | [test_room_with_only_a_preference_can_be_deactivated](../../backend/tests/test_preferred_room_rules.py#L223) | HTTP 401, assertion đòi 201. | FAIL |
| UT-210 | theo setUp / RoomManagementTests | [test_unused_room_can_still_be_deleted](../../backend/tests/test_preferred_room_rules.py#L307) | HTTP 401, assertion đòi 201. | FAIL |
| UT-211 | theo setUp / ClassLimitTests | [test_preference_does_not_block_lowering_the_limit](../../backend/tests/test_preferred_room_rules.py#L324) | HTTP 401, assertion đòi 201. | FAIL |
| UT-212 | theo setUp / ClassLimitTests | [test_preference_does_not_block_raising_the_limit](../../backend/tests/test_preferred_room_rules.py#L312) | HTTP 401, assertion đòi 201. | FAIL |
| UT-213 | theo setUp / ClassLimitTests | [test_real_room_still_decides_the_limit](../../backend/tests/test_preferred_room_rules.py#L329) | HTTP 401, assertion đòi 201. | FAIL |
| UT-214 | theo setUp / ClassLimitTests | [test_timetable_cannot_drift_from_the_preference](../../backend/tests/test_preferred_room_rules.py#L336) | HTTP 401, assertion đòi 201. | FAIL |
| UT-215 | theo setUp / PreferredRoomOptionTests | [test_busy_preference_is_shown_for_that_slot_only](../../backend/tests/test_preferred_room_rules.py#L346) | HTTP 401, assertion đòi 201. | FAIL |
| UT-216 | theo setUp / PreferredRoomOptionTests | [test_inactive_preference_is_listed_as_unavailable](../../backend/tests/test_preferred_room_rules.py#L370) | HTTP 401, assertion đòi 201. | FAIL |
| UT-217 | theo setUp / PreferredRoomOptionTests | [test_inactive_preference_stays_unavailable_on_an_invalid_day](../../backend/tests/test_preferred_room_rules.py#L387) | HTTP 401, assertion đòi 201. | FAIL |
| UT-218 | theo setUp / PreferredRoomOptionTests | [test_inactive_room_is_hidden_from_a_class_that_does_not_prefer_it](../../backend/tests/test_preferred_room_rules.py#L380) | HTTP 401, assertion đòi 201. | FAIL |
| UT-219 | theo setUp / PreferredRoomOptionTests | [test_small_preference_is_shown_as_too_small](../../backend/tests/test_preferred_room_rules.py#L363) | HTTP 401, assertion đòi 201. | FAIL |
| UT-220 | theo setUp / PreferredRoomOptionTests | [test_usable_flag_does_not_promise_a_free_slot](../../backend/tests/test_preferred_room_rules.py#L355) | HTTP 401, assertion đòi 201. | FAIL |
| UT-221 | theo setUp / PreferredRoomPostgresTests | [test_cancelling_a_preference_while_a_linked_session_is_created_postgres](../../backend/tests/test_preferred_room_rules.py#L471) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-222 | theo setUp / PreferredRoomPostgresTests | [test_capacity_reduction_and_booking_cannot_both_win_postgres](../../backend/tests/test_preferred_room_rules.py#L428) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-223 | theo setUp / PreferredRoomPostgresTests | [test_deactivation_and_booking_cannot_both_win_postgres](../../backend/tests/test_preferred_room_rules.py#L435) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-224 | theo setUp / PreferredRoomPostgresTests | [test_deactivation_sees_a_session_committed_while_waiting_postgres](../../backend/tests/test_preferred_room_rules.py#L506) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-225 | theo setUp / PreferredRoomPostgresTests | [test_opposite_preference_swaps_do_not_deadlock_postgres](../../backend/tests/test_preferred_room_rules.py#L495) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-226 | theo setUp / PreferredRoomPostgresTests | [test_preference_reads_the_room_committed_while_waiting_postgres](../../backend/tests/test_preferred_room_rules.py#L528) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-227 | theo setUp / PreferredRoomPostgresTests | [test_preference_write_returns_busy_when_the_lock_wait_expires_postgres](../../backend/tests/test_preferred_room_rules.py#L556) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-228 | theo setUp / PreferredRoomPostgresTests | [test_raising_the_limit_and_replacing_the_preference_stay_consistent_postgres](../../backend/tests/test_preferred_room_rules.py#L442) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-229 | theo setUp / PreferredRoomPostgresTests | [test_replacing_a_preference_while_its_session_changes_room_postgres](../../backend/tests/test_preferred_room_rules.py#L483) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-230 | theo setUp / PreferredRoomPostgresTests | [test_room_update_returns_busy_when_the_lock_wait_expires_postgres](../../backend/tests/test_preferred_room_rules.py#L545) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-231 | theo setUp / PreferredRoomPostgresTests | [test_two_admins_replacing_one_preference_keep_one_current_row_postgres](../../backend/tests/test_preferred_room_rules.py#L453) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-232 | theo setUp / PreferredRoomPostgresTests | [test_two_consultants_cannot_book_a_shared_preference_postgres](../../backend/tests/test_preferred_room_rules.py#L462) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |

## test_registrations

| ID | Role / fixture | Chức năng, bước và kỳ vọng trong source | Thực tế | Trạng thái |
|---|---|---|---|---|
| UT-233 | theo setUp / RegistrationTests | [test_alternative_endpoints_are_gone_without_changing_request](../../backend/tests/test_registrations.py#L124) | HTTP 401, assertion đòi 201. | FAIL |
| UT-234 | theo setUp / RegistrationTests | [test_approval_cannot_select_another_class_or_use_legacy_status](../../backend/tests/test_registrations.py#L138) | HTTP 401, assertion đòi 201. | FAIL |
| UT-235 | theo setUp / RegistrationTests | [test_available_classes_and_submit_uses_jwt_student](../../backend/tests/test_registrations.py#L71) | HTTP 401, assertion đòi 201. | FAIL |
| UT-236 | theo setUp / RegistrationTests | [test_capacity_full_at_submit_and_approve](../../backend/tests/test_registrations.py#L164) | HTTP 401, assertion đòi 201. | FAIL |
| UT-237 | student / RegistrationTests | [test_capacity_reduction_and_class_delete_preserve_history](../../backend/tests/test_registrations.py#L201) | HTTP 401, assertion đòi 201. | FAIL |
| UT-238 | theo setUp / RegistrationTests | [test_concurrent_last_seat_postgres](../../backend/tests/test_registrations.py#L283) | HTTP 401, assertion đòi 201. | FAIL |
| UT-239 | theo setUp / RegistrationTests | [test_concurrent_open_requests_postgres](../../backend/tests/test_registrations.py#L266) | HTTP 401, assertion đòi 201. | FAIL |
| UT-240 | consultant / RegistrationTests | [test_concurrent_review_same_request_postgres](../../backend/tests/test_registrations.py#L272) | HTTP 401, assertion đòi 201. | FAIL |
| UT-241 | theo setUp / RegistrationTests | [test_database_constraints_and_migration](../../backend/tests/test_registrations.py#L234) | HTTP 401, assertion đòi 201. | FAIL |
| UT-242 | theo setUp / RegistrationTests | [test_direct_approval_is_atomic_and_records_reviewer_history](../../backend/tests/test_registrations.py#L106) | HTTP 401, assertion đòi 201. | FAIL |
| UT-243 | theo setUp / RegistrationTests | [test_direct_concurrent_unique_indexes_postgres](../../backend/tests/test_registrations.py#L296) | HTTP 401, assertion đòi 201. | FAIL |
| UT-244 | student, teacher / RegistrationTests | [test_rbac_ownership_and_validation](../../backend/tests/test_registrations.py#L215) | HTTP 401, assertion đòi 201. | FAIL |
| UT-245 | theo setUp / RegistrationTests | [test_staff_rejects_request_with_note_and_student_can_register_again](../../backend/tests/test_registrations.py#L151) | HTTP 401, assertion đòi 201. | FAIL |
| UT-246 | student / RegistrationTests | [test_staff_search_filter_pagination_and_enrollment_cancel](../../backend/tests/test_registrations.py#L177) | HTTP 401, assertion đòi 201. | FAIL |
| UT-247 | theo setUp / RegistrationTests | [test_submit_validation_open_request_and_active_enrollment](../../backend/tests/test_registrations.py#L92) | HTTP 401, assertion đòi 201. | FAIL |

## test_rooms

| ID | Role / fixture | Chức năng, bước và kỳ vọng trong source | Thực tế | Trạng thái |
|---|---|---|---|---|
| UT-248 | admin, consultant, student, teacher / RoomTests | [test_all_endpoints_require_active_admin](../../backend/tests/test_rooms.py#L184) | HTTP 401, assertion đòi 201. | FAIL |
| UT-249 | theo setUp / RoomTests | [test_allocation_capacity_inactive_completed_missing](../../backend/tests/test_rooms.py#L102) | HTTP 401, assertion đòi 201. | FAIL |
| UT-250 | theo setUp / RoomTests | [test_allocation_success_conflicts_and_disjoint_slots](../../backend/tests/test_rooms.py#L91) | HTTP 401, assertion đòi 201. | FAIL |
| UT-251 | theo setUp / RoomTests | [test_allocation_validation_filters_and_missing_ids](../../backend/tests/test_rooms.py#L166) | HTTP 401, assertion đòi 201. | FAIL |
| UT-252 | theo setUp / RoomTests | [test_class_schedule_capacity_and_delete_protected](../../backend/tests/test_rooms.py#L124) | HTTP 401, assertion đòi 201. | FAIL |
| UT-253 | theo setUp / RoomTests | [test_completion_releases_room_preserves_history](../../backend/tests/test_rooms.py#L155) | HTTP 401, assertion đòi 201. | FAIL |
| UT-254 | theo setUp / RoomTests | [test_concurrent_allocation_and_room_capacity_reduction_postgres](../../backend/tests/test_rooms.py#L265) | HTTP 401, assertion đòi 201. | FAIL |
| UT-255 | theo setUp / RoomTests | [test_concurrent_allocation_and_schedule_change_postgres](../../backend/tests/test_rooms.py#L274) | HTTP 401, assertion đòi 201. | FAIL |
| UT-256 | theo setUp / RoomTests | [test_concurrent_allocation_same_room_or_same_class_postgres](../../backend/tests/test_rooms.py#L232) | HTTP 401, assertion đòi 201. | FAIL |
| UT-257 | theo setUp / RoomTests | [test_database_constraints_and_error_rollback](../../backend/tests/test_rooms.py#L202) | HTTP 401, assertion đòi 201. | FAIL |
| UT-258 | theo setUp / RoomTests | [test_database_unique_indexes_under_concurrent_inserts_postgres](../../backend/tests/test_rooms.py#L244) | HTTP 401, assertion đòi 201. | FAIL |
| UT-259 | theo setUp / RoomTests | [test_migration_upgrade_downgrade_in_temporary_database](../../backend/tests/test_rooms.py#L286) | HTTP 401, assertion đòi 201. | FAIL |
| UT-260 | theo setUp / RoomTests | [test_room_capacity_and_status_protected](../../backend/tests/test_rooms.py#L117) | HTTP 401, assertion đòi 201. | FAIL |
| UT-261 | theo setUp / RoomTests | [test_room_crud_uniqueness_and_soft_delete](../../backend/tests/test_rooms.py#L56) | HTTP 401, assertion đòi 201. | FAIL |
| UT-262 | theo setUp / RoomTests | [test_room_search_filters_sort_pagination](../../backend/tests/test_rooms.py#L81) | HTTP 401, assertion đòi 201. | FAIL |
| UT-263 | theo setUp / RoomTests | [test_room_validation](../../backend/tests/test_rooms.py#L73) | HTTP 401, assertion đòi 201. | FAIL |
| UT-264 | theo setUp / RoomTests | [test_update_cancel_retains_history_and_atomic_failure](../../backend/tests/test_rooms.py#L139) | HTTP 401, assertion đòi 201. | FAIL |

## test_scheduling

| ID | Role / fixture | Chức năng, bước và kỳ vọng trong source | Thực tế | Trạng thái |
|---|---|---|---|---|
| UT-265 | theo setUp / SchedulingTests | [test_assignment_class_state_missing_quota_validation_and_rbac](../../backend/tests/test_scheduling.py#L106) | HTTP 401, assertion đòi 201. | FAIL |
| UT-266 | teacher / SchedulingTests | [test_concurrent_slot_booking_postgres](../../backend/tests/test_scheduling.py#L208) | HTTP 401, assertion đòi 201. | FAIL |
| UT-267 | theo setUp / SchedulingTests | [test_conflicts_rollback_and_quota](../../backend/tests/test_scheduling.py#L85) | HTTP 401, assertion đòi 201. | FAIL |
| UT-268 | theo setUp / SchedulingTests | [test_existing_slot_conflict_and_room_changes](../../backend/tests/test_scheduling.py#L149) | HTTP 401, assertion đòi 201. | FAIL |
| UT-269 | theo setUp / SchedulingTests | [test_legacy_fixed_session_is_visible_and_blocks_new_booking](../../backend/tests/test_scheduling.py#L164) | HTTP 401, assertion đòi 201. | FAIL |
| UT-270 | theo setUp / SchedulingTests | [test_snapshot_cancelled_slot_and_course_without_target](../../backend/tests/test_scheduling.py#L120) | HTTP 401, assertion đòi 201. | FAIL |
| UT-271 | student, teacher / SchedulingTests | [test_week_validation_and_visibility](../../backend/tests/test_scheduling.py#L184) | HTTP 401, assertion đòi 201. | FAIL |
| UT-272 | theo setUp / SchedulingTests | [test_weekly_flexible_sessions_and_legacy_visibility](../../backend/tests/test_scheduling.py#L69) | HTTP 401, assertion đòi 201. | FAIL |

## test_scheduling_foundation

| ID | Role / fixture | Chức năng, bước và kỳ vọng trong source | Thực tế | Trạng thái |
|---|---|---|---|---|
| UT-273 | theo setUp / GenerateTargetTests | [test_generate_accepts_exact_target_and_rejects_one_over](../../backend/tests/test_scheduling_foundation.py#L124) | HTTP 401, assertion đòi 201. | FAIL |
| UT-274 | theo setUp / GenerateTargetTests | [test_generate_counts_sessions_already_scheduled](../../backend/tests/test_scheduling_foundation.py#L133) | HTTP 401, assertion đòi 201. | FAIL |
| UT-275 | theo setUp / GenerateTargetTests | [test_generate_is_atomic_when_one_date_conflicts](../../backend/tests/test_scheduling_foundation.py#L141) | HTTP 401, assertion đòi 201. | FAIL |
| UT-276 | theo setUp / GenerateTargetTests | [test_generate_rejects_batch_over_target_without_creating_sessions](../../backend/tests/test_scheduling_foundation.py#L115) | HTTP 401, assertion đòi 201. | FAIL |
| UT-277 | theo setUp / FreshLockTests | [test_legacy_create_uses_room_values_at_lock_time](../../backend/tests/test_scheduling_foundation.py#L201) | HTTP 401, assertion đòi 201. | FAIL |
| UT-278 | theo setUp / FreshLockTests | [test_legacy_create_uses_teacher_values_at_lock_time](../../backend/tests/test_scheduling_foundation.py#L210) | HTTP 401, assertion đòi 201. | FAIL |
| UT-279 | theo setUp / FreshLockTests | [test_lock_room_replaces_values_loaded_earlier](../../backend/tests/test_scheduling_foundation.py#L161) | HTTP 401, assertion đòi 201. | FAIL |
| UT-280 | teacher / FreshLockTests | [test_lock_teacher_replaces_values_loaded_earlier](../../backend/tests/test_scheduling_foundation.py#L174) | Hoàn thành các assertion. | PASS |
| UT-281 | theo setUp / FreshLockTests | [test_makeup_uses_room_values_at_lock_time](../../backend/tests/test_scheduling_foundation.py#L192) | HTTP 401, assertion đòi 201. | FAIL |
| UT-282 | theo setUp / FreshLockTests | [test_weekly_schedule_uses_room_values_at_lock_time](../../backend/tests/test_scheduling_foundation.py#L184) | HTTP 401, assertion đòi 201. | FAIL |
| UT-283 | theo setUp / ScheduleWriteUnitTests | [test_current_time_uses_business_timezone](../../backend/tests/test_scheduling_foundation.py#L250) | Hoàn thành các assertion. | PASS |
| UT-284 | theo setUp / ScheduleWriteUnitTests | [test_known_unique_constraints_get_specific_messages](../../backend/tests/test_scheduling_foundation.py#L228) | Hoàn thành các assertion. | PASS |
| UT-285 | theo setUp / ScheduleWriteUnitTests | [test_lock_timeout_is_only_sent_to_postgresql](../../backend/tests/test_scheduling_foundation.py#L241) | Hoàn thành các assertion. | PASS |
| UT-286 | theo setUp / ScheduleWriteUnitTests | [test_other_integrity_errors_keep_the_safe_fallback](../../backend/tests/test_scheduling_foundation.py#L233) | Hoàn thành các assertion. | PASS |
| UT-287 | theo setUp / SchedulingFoundationPostgresTests | [test_concurrent_generate_for_one_class_never_exceeds_target_postgres](../../backend/tests/test_scheduling_foundation.py#L391) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-288 | theo setUp / SchedulingFoundationPostgresTests | [test_concurrent_generate_on_shared_room_keeps_batches_atomic_postgres](../../backend/tests/test_scheduling_foundation.py#L403) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-289 | theo setUp / SchedulingFoundationPostgresTests | [test_deadlock_returns_safe_busy_error_postgres](../../backend/tests/test_scheduling_foundation.py#L372) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-290 | theo setUp / SchedulingFoundationPostgresTests | [test_every_schedule_write_stops_waiting_for_locks_postgres](../../backend/tests/test_scheduling_foundation.py#L320) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-291 | theo setUp / SchedulingFoundationPostgresTests | [test_lock_timeout_does_not_outlive_the_transaction_postgres](../../backend/tests/test_scheduling_foundation.py#L349) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-292 | theo setUp / SchedulingFoundationPostgresTests | [test_makeup_slot_conflict_from_database_gets_specific_message_postgres](../../backend/tests/test_scheduling_foundation.py#L309) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-293 | theo setUp / SchedulingFoundationPostgresTests | [test_slot_conflicts_from_database_get_specific_messages_postgres](../../backend/tests/test_scheduling_foundation.py#L286) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-294 | theo setUp / SchedulingFoundationPostgresTests | [test_waiting_makeup_uses_capacity_committed_by_lock_holder_postgres](../../backend/tests/test_scheduling_foundation.py#L424) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-295 | theo setUp / SchedulingFoundationPostgresTests | [test_weekly_batches_in_opposite_order_do_not_deadlock_postgres](../../backend/tests/test_scheduling_foundation.py#L410) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |

## test_scheduling_rules

| ID | Role / fixture | Chức năng, bước và kỳ vọng trong source | Thực tế | Trạng thái |
|---|---|---|---|---|
| UT-296 | theo setUp / RegularScheduleTests | [test_246_class_only_accepts_monday_wednesday_friday](../../backend/tests/test_scheduling_rules.py#L109) | HTTP 401, assertion đòi 201. | FAIL |
| UT-297 | theo setUp / RegularScheduleTests | [test_357_class_only_accepts_tuesday_thursday_saturday](../../backend/tests/test_scheduling_rules.py#L118) | HTTP 401, assertion đòi 201. | FAIL |
| UT-298 | theo setUp / RegularScheduleTests | [test_class_date_range_includes_both_boundaries](../../backend/tests/test_scheduling_rules.py#L133) | HTTP 401, assertion đòi 201. | FAIL |
| UT-299 | theo setUp / RegularScheduleTests | [test_class_without_date_range_can_be_scheduled](../../backend/tests/test_scheduling_rules.py#L141) | HTTP 401, assertion đòi 201. | FAIL |
| UT-300 | theo setUp / RegularScheduleTests | [test_later_shift_of_today_can_still_be_scheduled](../../backend/tests/test_scheduling_rules.py#L156) | HTTP 401, assertion đòi 201. | FAIL |
| UT-301 | theo setUp / RegularScheduleTests | [test_one_invalid_session_rejects_the_whole_request](../../backend/tests/test_scheduling_rules.py#L164) | HTTP 401, assertion đòi 201. | FAIL |
| UT-302 | theo setUp / RegularScheduleTests | [test_past_day_is_rejected](../../backend/tests/test_scheduling_rules.py#L144) | HTTP 401, assertion đòi 201. | FAIL |
| UT-303 | theo setUp / RegularScheduleTests | [test_session_must_use_the_shift_of_the_class](../../backend/tests/test_scheduling_rules.py#L126) | HTTP 401, assertion đòi 201. | FAIL |
| UT-304 | theo setUp / RegularScheduleTests | [test_start_time_of_today_is_the_cutoff](../../backend/tests/test_scheduling_rules.py#L149) | HTTP 401, assertion đòi 201. | FAIL |
| UT-305 | theo setUp / RegularScheduleTests | [test_write_request_cannot_choose_a_purpose](../../backend/tests/test_scheduling_rules.py#L169) | HTTP 401, assertion đòi 201. | FAIL |
| UT-306 | theo setUp / MakeupRuleTests | [test_cancelled_session_and_makeup_are_not_counted_twice](../../backend/tests/test_scheduling_rules.py#L226) | HTTP 401, assertion đòi 201. | FAIL |
| UT-307 | theo setUp / MakeupRuleTests | [test_makeup_cannot_start_in_the_past](../../backend/tests/test_scheduling_rules.py#L189) | HTTP 401, assertion đòi 201. | FAIL |
| UT-308 | theo setUp / MakeupRuleTests | [test_makeup_may_leave_weekday_shift_and_class_dates](../../backend/tests/test_scheduling_rules.py#L180) | HTTP 401, assertion đòi 201. | FAIL |
| UT-309 | theo setUp / MakeupRuleTests | [test_makeup_needs_a_cancelled_session_without_replacement](../../backend/tests/test_scheduling_rules.py#L212) | HTTP 401, assertion đòi 201. | FAIL |
| UT-310 | theo setUp / MakeupRuleTests | [test_makeup_respects_session_target](../../backend/tests/test_scheduling_rules.py#L220) | HTTP 401, assertion đòi 201. | FAIL |
| UT-311 | theo setUp / MakeupRuleTests | [test_makeup_still_checks_rooms_teacher_and_class_conflicts](../../backend/tests/test_scheduling_rules.py#L197) | HTTP 401, assertion đòi 201. | FAIL |
| UT-312 | theo setUp / RoomRuleTests | [test_one_room_can_be_used_in_two_shifts](../../backend/tests/test_scheduling_rules.py#L251) | HTTP 401, assertion đòi 201. | FAIL |
| UT-313 | theo setUp / RoomRuleTests | [test_two_classes_can_share_a_slot_in_different_rooms](../../backend/tests/test_scheduling_rules.py#L246) | HTTP 401, assertion đòi 201. | FAIL |
| UT-314 | theo setUp / RoomRuleTests | [test_unusable_rooms_are_rejected_and_exact_capacity_is_accepted](../../backend/tests/test_scheduling_rules.py#L236) | HTTP 401, assertion đòi 201. | FAIL |
| UT-315 | theo setUp / AvailabilityTests | [test_class_teacher_and_target_problems_are_never_available](../../backend/tests/test_scheduling_rules.py#L292) | HTTP 401, assertion đòi 201. | FAIL |
| UT-316 | theo setUp / AvailabilityTests | [test_room_allocation_does_not_mark_a_room_as_busy](../../backend/tests/test_scheduling_rules.py#L310) | HTTP 401, assertion đòi 201. | FAIL |
| UT-317 | theo setUp / AvailabilityTests | [test_room_problems_are_never_available](../../backend/tests/test_scheduling_rules.py#L284) | HTTP 401, assertion đòi 201. | FAIL |
| UT-318 | theo setUp / AvailabilityTests | [test_timetable_problems_are_never_available](../../backend/tests/test_scheduling_rules.py#L275) | HTTP 401, assertion đòi 201. | FAIL |
| UT-319 | theo setUp / AvailabilityTests | [test_valid_slot_keeps_existing_response_fields](../../backend/tests/test_scheduling_rules.py#L271) | HTTP 401, assertion đòi 201. | FAIL |
| UT-320 | theo setUp / RoomOptionsTests | [test_invalid_regular_slot_offers_no_room](../../backend/tests/test_scheduling_rules.py#L365) | HTTP 401, assertion đòi 201. | FAIL |
| UT-321 | theo setUp / RoomOptionsTests | [test_lists_each_room_with_capacity_availability_and_reason](../../backend/tests/test_scheduling_rules.py#L334) | HTTP 401, assertion đòi 201. | FAIL |
| UT-322 | theo setUp / RoomOptionsTests | [test_makeup_purpose_skips_only_the_fixed_timetable](../../backend/tests/test_scheduling_rules.py#L388) | HTTP 401, assertion đòi 201. | FAIL |
| UT-323 | theo setUp / RoomOptionsTests | [test_makeup_purpose_still_reports_conflicts](../../backend/tests/test_scheduling_rules.py#L399) | HTTP 401, assertion đòi 201. | FAIL |
| UT-324 | student, teacher / RoomOptionsTests | [test_only_admin_and_consultant_can_read_room_options](../../backend/tests/test_scheduling_rules.py#L487) | HTTP 401, assertion đòi 201. | FAIL |
| UT-325 | theo setUp / RoomOptionsTests | [test_regular_slot_reports_busy_class_teacher_and_target](../../backend/tests/test_scheduling_rules.py#L375) | HTTP 401, assertion đòi 201. | FAIL |
| UT-326 | theo setUp / RoomOptionsTests | [test_room_allocation_is_not_a_booking](../../backend/tests/test_scheduling_rules.py#L480) | HTTP 401, assertion đòi 201. | FAIL |
| UT-327 | theo setUp / RoomOptionsTests | [test_room_change_does_not_recheck_an_old_off_timetable_session](../../backend/tests/test_scheduling_rules.py#L457) | HTTP 401, assertion đòi 201. | FAIL |
| UT-328 | theo setUp / RoomOptionsTests | [test_room_change_excludes_only_its_own_session](../../backend/tests/test_scheduling_rules.py#L406) | HTTP 401, assertion đòi 201. | FAIL |
| UT-329 | theo setUp / RoomOptionsTests | [test_room_change_input_must_identify_the_session](../../backend/tests/test_scheduling_rules.py#L418) | HTTP 401, assertion đòi 201. | FAIL |
| UT-330 | theo setUp / RoomOptionsTests | [test_room_change_rejects_cancelled_session](../../backend/tests/test_scheduling_rules.py#L451) | HTTP 401, assertion đòi 201. | FAIL |
| UT-331 | student / RoomOptionsTests | [test_room_change_time_and_attendance_rules](../../backend/tests/test_scheduling_rules.py#L431) | HTTP 401, assertion đòi 201. | FAIL |
| UT-332 | theo setUp / RoomOptionsTests | [test_room_is_free_again_in_another_shift](../../backend/tests/test_scheduling_rules.py#L359) | HTTP 401, assertion đòi 201. | FAIL |
| UT-333 | theo setUp / RoomOptionsTests | [test_room_options_is_read_only](../../backend/tests/test_scheduling_rules.py#L472) | HTTP 401, assertion đòi 201. | FAIL |
| UT-334 | theo setUp / SchedulingClassListTests | [test_default_room_reports_whether_it_is_usable](../../backend/tests/test_scheduling_rules.py#L522) | HTTP 401, assertion đòi 201. | FAIL |
| UT-335 | theo setUp / SchedulingClassListTests | [test_returns_timetable_and_keeps_existing_fields](../../backend/tests/test_scheduling_rules.py#L511) | HTTP 401, assertion đòi 201. | FAIL |
| UT-336 | student, teacher / SchedulingClassListTests | [test_student_and_teacher_cannot_read_scheduling_classes](../../backend/tests/test_scheduling_rules.py#L533) | HTTP 401, assertion đòi 403. | FAIL |
| UT-337 | theo setUp / SchedulingRulesPostgresTests | [test_concurrent_makeups_cannot_share_a_room_postgres](../../backend/tests/test_scheduling_rules.py#L605) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-338 | theo setUp / SchedulingRulesPostgresTests | [test_database_rejects_duplicate_room_slot_inserts_postgres](../../backend/tests/test_scheduling_rules.py#L580) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-339 | theo setUp / SchedulingRulesPostgresTests | [test_two_consultants_choosing_different_rooms_both_succeed_postgres](../../backend/tests/test_scheduling_rules.py#L570) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-340 | consultant / SchedulingRulesPostgresTests | [test_two_consultants_choosing_one_room_get_one_booking_postgres](../../backend/tests/test_scheduling_rules.py#L557) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |

## test_seed_demo

| ID | Role / fixture | Chức năng, bước và kỳ vọng trong source | Thực tế | Trạng thái |
|---|---|---|---|---|
| UT-341 | theo setUp / SeedDemoDataTests | [test_apply_twice_does_not_duplicate_or_reset_data](../../backend/tests/test_seed_demo.py#L196) | Assertion nhận 1, kỳ vọng 0. | FAIL |
| UT-342 | theo setUp / SeedDemoDataTests | [test_cancelling_the_preferred_room_keeps_the_demo_valid](../../backend/tests/test_seed_demo.py#L150) | Fixture lịch bị chặn 409 khi lớp còn pending. | FAIL |
| UT-343 | theo setUp / SeedDemoDataTests | [test_changing_the_room_of_a_session_keeps_the_demo_valid](../../backend/tests/test_seed_demo.py#L155) | Fixture lịch bị chặn 409 khi lớp còn pending. | FAIL |
| UT-344 | admin / SeedDemoDataTests | [test_empty_database_gets_one_natural_admin](../../backend/tests/test_seed_demo.py#L91) | Fixture lịch bị chặn 409 khi lớp còn pending. | FAIL |
| UT-345 | admin / SeedDemoDataTests | [test_existing_admin_identity_and_password_are_preserved](../../backend/tests/test_seed_demo.py#L102) | Fixture lịch bị chặn 409 khi lớp còn pending. | FAIL |
| UT-346 | theo setUp / SeedDemoDataTests | [test_link_to_the_preferred_room_of_another_class_is_invalid](../../backend/tests/test_seed_demo.py#L165) | Fixture lịch bị chặn 409 khi lớp còn pending. | FAIL |
| UT-347 | theo setUp / SeedDemoDataTests | [test_new_sessions_do_not_depend_on_the_preferred_room](../../backend/tests/test_seed_demo.py#L132) | Fixture lịch bị chặn 409 khi lớp còn pending. | FAIL |
| UT-348 | theo setUp / SeedDemoDataTests | [test_older_sessions_may_keep_their_allocation_link](../../backend/tests/test_seed_demo.py#L160) | Fixture lịch bị chặn 409 khi lớp còn pending. | FAIL |
| UT-349 | theo setUp / SeedDemoDataTests | [test_reapply_preserves_edits_and_intentional_deletions](../../backend/tests/test_seed_demo.py#L180) | Fixture lịch bị chặn 409 khi lớp còn pending. | FAIL |
| UT-350 | theo setUp / SeedDemoDataTests | [test_replacing_the_preferred_room_keeps_the_demo_valid](../../backend/tests/test_seed_demo.py#L140) | Fixture lịch bị chặn 409 khi lớp còn pending. | FAIL |
| UT-351 | theo setUp / SeedDemoDataTests | [test_room_change_history_must_match_the_current_room](../../backend/tests/test_seed_demo.py#L170) | Fixture lịch bị chặn 409 khi lớp còn pending. | FAIL |
| UT-352 | theo setUp / SeedDemoDataTests | [test_seed_creates_a_dataset_that_passes_validation](../../backend/tests/test_seed_demo.py#L110) | Fixture lịch bị chặn 409 khi lớp còn pending. | FAIL |
| UT-353 | theo setUp / SeedDemoRuleTests | [test_confirmed_lesson_must_still_follow_the_timetable](../../backend/tests/test_seed_demo.py#L227) | Hoàn thành các assertion. | PASS |
| UT-354 | theo setUp / SeedDemoRuleTests | [test_past_unconfirmed_session_is_rejected](../../backend/tests/test_seed_demo.py#L230) | Hoàn thành các assertion. | PASS |
| UT-355 | theo setUp / SeedDemoRuleTests | [test_two_sessions_of_a_class_cannot_share_a_slot](../../backend/tests/test_seed_demo.py#L233) | Hoàn thành các assertion. | PASS |
| UT-356 | theo setUp / SeedDemoRuleTests | [test_wrong_weekday_is_rejected](../../backend/tests/test_seed_demo.py#L224) | Hoàn thành các assertion. | PASS |
| UT-357 | theo setUp / SeedDemoTargetTests | [test_apply_accepts_a_separate_demo_or_test_database](../../backend/tests/test_seed_demo.py#L300) | Hoàn thành các assertion. | PASS |
| UT-358 | theo setUp / SeedDemoTargetTests | [test_apply_checks_the_connected_database_before_writing](../../backend/tests/test_seed_demo.py#L352) | Hoàn thành các assertion. | PASS |
| UT-359 | theo setUp / SeedDemoTargetTests | [test_apply_refuses_the_primary_database_and_unverifiable_targets](../../backend/tests/test_seed_demo.py#L277) | Hoàn thành các assertion. | PASS |
| UT-360 | theo setUp / SeedDemoTargetTests | [test_apply_requires_an_explicitly_named_database](../../backend/tests/test_seed_demo.py#L270) | Hoàn thành các assertion. | PASS |
| UT-361 | theo setUp / SeedDemoTargetTests | [test_apply_stops_before_connecting_without_a_named_database](../../backend/tests/test_seed_demo.py#L344) | Hoàn thành các assertion. | PASS |
| UT-362 | theo setUp / SeedDemoTargetTests | [test_connected_database_may_match_the_named_target](../../backend/tests/test_seed_demo.py#L365) | Hoàn thành các assertion. | PASS |
| UT-363 | theo setUp / SeedDemoTargetTests | [test_demo_database_on_its_own_port_is_accepted_in_every_mode](../../backend/tests/test_seed_demo.py#L322) | Hoàn thành các assertion. | PASS |
| UT-364 | theo setUp / SeedDemoTargetTests | [test_dry_run_stops_before_connecting_without_a_named_database](../../backend/tests/test_seed_demo.py#L336) | Hoàn thành các assertion. | PASS |
| UT-365 | theo setUp / SeedDemoTargetTests | [test_local_mode_refuses_another_demo_database](../../backend/tests/test_seed_demo.py#L330) | Hoàn thành các assertion. | PASS |
| UT-366 | theo setUp / SeedDemoTargetTests | [test_read_only_modes_refuse_the_primary_server](../../backend/tests/test_seed_demo.py#L314) | Hoàn thành các assertion. | PASS |
| UT-367 | theo setUp / SeedDemoTargetTests | [test_read_only_modes_require_an_explicit_database](../../backend/tests/test_seed_demo.py#L306) | Hoàn thành các assertion. | PASS |
| UT-368 | theo setUp / SeedDemoTargetTests | [test_separate_test_database_is_accepted](../../backend/tests/test_seed_demo.py#L265) | Hoàn thành các assertion. | PASS |
| UT-369 | theo setUp / SeedDemoTargetTests | [test_unsafe_targets_are_refused_before_connecting](../../backend/tests/test_seed_demo.py#L251) | Hoàn thành các assertion. | PASS |

## test_session_lifecycle

| ID | Role / fixture | Chức năng, bước và kỳ vọng trong source | Thực tế | Trạng thái |
|---|---|---|---|---|
| UT-370 | theo setUp / SessionLifecycleTests | [test_admin_sets_missing_legacy_target_explicitly](../../backend/tests/test_session_lifecycle.py#L233) | HTTP 401, assertion đòi 201. | FAIL |
| UT-371 | theo setUp / SessionLifecycleTests | [test_completion_counts_moved_and_makeup_sessions_once](../../backend/tests/test_session_lifecycle.py#L98) | HTTP 401, assertion đòi 201. | FAIL |
| UT-372 | theo setUp / SessionLifecycleTests | [test_concurrent_double_confirmation_postgres](../../backend/tests/test_session_lifecycle.py#L283) | HTTP 401, assertion đòi 201. | FAIL |
| UT-373 | theo setUp / SessionLifecycleTests | [test_concurrent_makeup_and_cancel_vs_confirm_postgres](../../backend/tests/test_session_lifecycle.py#L249) | HTTP 401, assertion đòi 201. | FAIL |
| UT-374 | theo setUp / SessionLifecycleTests | [test_full_lifecycle_cancel_makeup_confirm_complete_and_outcomes](../../backend/tests/test_session_lifecycle.py#L121) | HTTP 401, assertion đòi 201. | FAIL |
| UT-375 | theo setUp / SessionLifecycleTests | [test_normal_cancel_future_and_attendance_protection](../../backend/tests/test_session_lifecycle.py#L179) | HTTP 401, assertion đòi 201. | FAIL |
| UT-376 | student, teacher / SessionLifecycleTests | [test_role_scope_and_legacy_unconfirmed_reconciliation](../../backend/tests/test_session_lifecycle.py#L202) | HTTP 401, assertion đòi 201. | FAIL |

## test_session_policy

| ID | Role / fixture | Chức năng, bước và kỳ vọng trong source | Thực tế | Trạng thái |
|---|---|---|---|---|
| UT-377 | admin, consultant, student, teacher / SessionPolicyTests | [test_cancellation_boundaries_and_attendance_protection](../../backend/tests/test_session_policy.py#L12) | Hoàn thành các assertion. | PASS |
| UT-378 | admin, consultant / SessionPolicyTests | [test_room_change_keeps_admin_exception_and_confirmation_lock](../../backend/tests/test_session_policy.py#L39) | Hoàn thành các assertion. | PASS |

## test_session_room_changes

| ID | Role / fixture | Chức năng, bước và kỳ vọng trong source | Thực tế | Trạng thái |
|---|---|---|---|---|
| UT-379 | theo setUp / RoomChangeRuleTests | [test_admin_cannot_change_session_with_attendance](../../backend/tests/test_session_room_changes.py#L134) | HTTP 401, assertion đòi 201. | FAIL |
| UT-380 | theo setUp / RoomChangeRuleTests | [test_admin_change_after_start_is_recorded_as_exception](../../backend/tests/test_session_room_changes.py#L127) | HTTP 401, assertion đòi 201. | FAIL |
| UT-381 | theo setUp / RoomChangeRuleTests | [test_admin_change_before_start_is_not_an_exception](../../backend/tests/test_session_room_changes.py#L122) | HTTP 401, assertion đòi 201. | FAIL |
| UT-382 | theo setUp / RoomChangeRuleTests | [test_both_rooms_are_locked_in_ascending_order](../../backend/tests/test_session_room_changes.py#L268) | HTTP 401, assertion đòi 201. | FAIL |
| UT-383 | theo setUp / RoomChangeRuleTests | [test_cancelled_booking_does_not_hold_the_room](../../backend/tests/test_session_room_changes.py#L183) | HTTP 401, assertion đòi 201. | FAIL |
| UT-384 | theo setUp / RoomChangeRuleTests | [test_cancelled_session_cannot_change_room](../../backend/tests/test_session_room_changes.py#L142) | HTTP 401, assertion đòi 201. | FAIL |
| UT-385 | theo setUp / RoomChangeRuleTests | [test_completed_session_cannot_change_room](../../backend/tests/test_session_room_changes.py#L148) | HTTP 401, assertion đòi 201. | FAIL |
| UT-386 | theo setUp / RoomChangeRuleTests | [test_consultant_can_change_until_the_second_before_start](../../backend/tests/test_session_room_changes.py#L113) | HTTP 401, assertion đòi 201. | FAIL |
| UT-387 | theo setUp / RoomChangeRuleTests | [test_consultant_cannot_change_after_start](../../backend/tests/test_session_room_changes.py#L117) | HTTP 401, assertion đòi 201. | FAIL |
| UT-388 | theo setUp / RoomChangeRuleTests | [test_consultant_changes_room_before_start](../../backend/tests/test_session_room_changes.py#L96) | HTTP 401, assertion đòi 201. | FAIL |
| UT-389 | theo setUp / RoomChangeRuleTests | [test_expected_room_must_match_current_room](../../backend/tests/test_session_room_changes.py#L207) | HTTP 401, assertion đòi 201. | FAIL |
| UT-390 | theo setUp / RoomChangeRuleTests | [test_history_failure_rolls_back_the_room_change](../../backend/tests/test_session_room_changes.py#L220) | HTTP 401, assertion đòi 201. | FAIL |
| UT-391 | theo setUp / RoomChangeRuleTests | [test_invalid_requests_are_rejected](../../backend/tests/test_session_room_changes.py#L212) | HTTP 401, assertion đòi 201. | FAIL |
| UT-392 | theo setUp / RoomChangeRuleTests | [test_old_off_timetable_session_can_still_change_room](../../backend/tests/test_session_room_changes.py#L230) | HTTP 401, assertion đòi 201. | FAIL |
| UT-393 | theo setUp / RoomChangeRuleTests | [test_old_room_becomes_available_after_the_change](../../backend/tests/test_session_room_changes.py#L234) | HTTP 401, assertion đòi 201. | FAIL |
| UT-394 | theo setUp / RoomChangeRuleTests | [test_reason_is_required_and_trimmed](../../backend/tests/test_session_room_changes.py#L193) | HTTP 401, assertion đòi 201. | FAIL |
| UT-395 | theo setUp / RoomChangeRuleTests | [test_room_options_follow_the_new_room](../../backend/tests/test_session_room_changes.py#L240) | HTTP 401, assertion đòi 201. | FAIL |
| UT-396 | theo setUp / RoomChangeRuleTests | [test_room_used_at_another_time_is_free](../../backend/tests/test_session_room_changes.py#L177) | HTTP 401, assertion đòi 201. | FAIL |
| UT-397 | theo setUp / RoomChangeRuleTests | [test_same_room_is_rejected](../../backend/tests/test_session_room_changes.py#L187) | HTTP 401, assertion đòi 201. | FAIL |
| UT-398 | theo setUp / RoomChangeRuleTests | [test_target_room_is_read_again_when_locked](../../backend/tests/test_session_room_changes.py#L250) | HTTP 401, assertion đòi 201. | FAIL |
| UT-399 | theo setUp / RoomChangeRuleTests | [test_target_room_must_be_active_and_large_enough](../../backend/tests/test_session_room_changes.py#L158) | HTTP 401, assertion đòi 201. | FAIL |
| UT-400 | theo setUp / RoomChangeRuleTests | [test_target_room_must_be_free_in_the_same_slot](../../backend/tests/test_session_room_changes.py#L170) | HTTP 401, assertion đòi 201. | FAIL |
| UT-401 | theo setUp / RoomChangePreservationTests | [test_progress_attendance_confirmation_and_makeup_are_preserved](../../backend/tests/test_session_room_changes.py#L285) | HTTP 401, assertion đòi 201. | FAIL |
| UT-402 | theo setUp / RoomChangePreservationTests | [test_room_allocation_link_is_not_rewritten](../../backend/tests/test_session_room_changes.py#L310) | HTTP 401, assertion đòi 201. | FAIL |
| UT-403 | theo setUp / RoomChangeHistoryTests | [test_history_cannot_be_edited_through_the_api](../../backend/tests/test_session_room_changes.py#L352) | HTTP 401, assertion đòi 201. | FAIL |
| UT-404 | theo setUp / RoomChangeHistoryTests | [test_history_is_newest_first](../../backend/tests/test_session_room_changes.py#L331) | HTTP 401, assertion đòi 201. | FAIL |
| UT-405 | theo setUp / RoomChangeHistoryTests | [test_history_of_unknown_session_is_not_found](../../backend/tests/test_session_room_changes.py#L363) | HTTP 401, assertion đòi 201. | FAIL |
| UT-406 | theo setUp / RoomChangeHistoryTests | [test_history_only_lists_the_requested_session](../../backend/tests/test_session_room_changes.py#L339) | HTTP 401, assertion đòi 201. | FAIL |
| UT-407 | theo setUp / RoomChangeHistoryTests | [test_history_survives_when_a_room_stops_operating](../../backend/tests/test_session_room_changes.py#L344) | HTTP 401, assertion đòi 201. | FAIL |
| UT-408 | theo setUp / RoomChangeHistoryTests | [test_room_in_history_cannot_be_deleted](../../backend/tests/test_session_room_changes.py#L367) | HTTP 401, assertion đòi 201. | FAIL |
| UT-409 | student, teacher / RoomChangeAccessTests | [test_each_role_can_only_use_its_own_routes](../../backend/tests/test_session_room_changes.py#L378) | HTTP 401, assertion đòi 201. | FAIL |
| UT-410 | theo setUp / RoomChangeSchemaTests | [test_database_rejects_invalid_history](../../backend/tests/test_session_room_changes.py#L422) | HTTP 401, assertion đòi 201. | FAIL |
| UT-411 | theo setUp / RoomChangeSchemaTests | [test_downgrade_refuses_to_drop_existing_history](../../backend/tests/test_session_room_changes.py#L449) | HTTP 401, assertion đòi 201. | FAIL |
| UT-412 | theo setUp / RoomChangeSchemaTests | [test_migration_upgrade_and_downgrade_on_sqlite](../../backend/tests/test_session_room_changes.py#L474) | HTTP 401, assertion đòi 201. | FAIL |
| UT-413 | theo setUp / RoomChangeSchemaTests | [test_migration_upgrade_and_downgrade_postgres](../../backend/tests/test_session_room_changes.py#L479) | HTTP 401, assertion đòi 201. | FAIL |
| UT-414 | theo setUp / RoomChangeSchemaTests | [test_referenced_rows_cannot_be_physically_deleted](../../backend/tests/test_session_room_changes.py#L439) | HTTP 401, assertion đòi 201. | FAIL |
| UT-415 | theo setUp / RoomChangeSchemaTests | [test_table_matches_the_model_and_defaults_apply](../../backend/tests/test_session_room_changes.py#L411) | HTTP 401, assertion đòi 201. | FAIL |
| UT-416 | theo setUp / RoomChangePostgresTests | [test_admin_change_and_attendance_stay_consistent_postgres](../../backend/tests/test_session_room_changes.py#L594) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-417 | theo setUp / RoomChangePostgresTests | [test_lock_timeout_returns_safe_busy_error_postgres](../../backend/tests/test_session_room_changes.py#L635) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-418 | theo setUp / RoomChangePostgresTests | [test_new_booking_and_room_change_cannot_share_a_room_postgres](../../backend/tests/test_session_room_changes.py#L548) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-419 | theo setUp / RoomChangePostgresTests | [test_opposite_room_changes_do_not_deadlock_postgres](../../backend/tests/test_session_room_changes.py#L564) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-420 | theo setUp / RoomChangePostgresTests | [test_room_change_and_cancel_stay_consistent_postgres](../../backend/tests/test_session_room_changes.py#L578) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-421 | theo setUp / RoomChangePostgresTests | [test_two_people_changing_one_session_do_not_overwrite_each_other_postgres](../../backend/tests/test_session_room_changes.py#L525) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-422 | theo setUp / RoomChangePostgresTests | [test_two_sessions_cannot_move_into_one_room_postgres](../../backend/tests/test_session_room_changes.py#L538) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-423 | theo setUp / RoomChangePostgresTests | [test_unique_index_is_the_final_guard_postgres](../../backend/tests/test_session_room_changes.py#L648) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |
| UT-424 | theo setUp / RoomChangePostgresTests | [test_waiting_change_uses_capacity_committed_by_lock_holder_postgres](../../backend/tests/test_session_room_changes.py#L615) | Nhánh PG cần schema riêng cho từng lớp test. | BLOCKED |

## test_teacher_assignments

| ID | Role / fixture | Chức năng, bước và kỳ vọng trong source | Thực tế | Trạng thái |
|---|---|---|---|---|
| UT-425 | theo setUp / TeacherAssignmentTests | [test_assign_conflicts_and_disjoint_schedules](../../backend/tests/test_teacher_assignments.py#L50) | HTTP 401, assertion đòi 201. | FAIL |
| UT-426 | theo setUp / TeacherAssignmentTests | [test_change_teacher_cancel_and_history](../../backend/tests/test_teacher_assignments.py#L94) | HTTP 401, assertion đòi 201. | FAIL |
| UT-427 | theo setUp / TeacherAssignmentTests | [test_completion_releases_teacher_and_room_atomically](../../backend/tests/test_teacher_assignments.py#L144) | HTTP 401, assertion đòi 201. | FAIL |
| UT-428 | theo setUp / TeacherAssignmentTests | [test_concurrent_assignment_schedule_edit_and_completion_postgres](../../backend/tests/test_teacher_assignments.py#L260) | HTTP 401, assertion đòi 201. | FAIL |
| UT-429 | theo setUp / TeacherAssignmentTests | [test_concurrent_same_teacher_or_class_postgres](../../backend/tests/test_teacher_assignments.py#L226) | HTTP 401, assertion đòi 201. | FAIL |
| UT-430 | theo setUp / TeacherAssignmentTests | [test_database_constraints_and_write_rollback](../../backend/tests/test_teacher_assignments.py#L198) | HTTP 401, assertion đòi 201. | FAIL |
| UT-431 | admin, consultant, student, teacher / TeacherAssignmentTests | [test_jwt_and_rbac_on_every_endpoint](../../backend/tests/test_teacher_assignments.py#L179) | HTTP 401, assertion đòi 201. | FAIL |
| UT-432 | theo setUp / TeacherAssignmentTests | [test_migration_upgrade_downgrade_on_temporary_database](../../backend/tests/test_teacher_assignments.py#L283) | HTTP 401, assertion đòi 201. | FAIL |
| UT-433 | admin, consultant, student, teacher / TeacherAssignmentTests | [test_only_active_teachers_and_unfinished_classes](../../backend/tests/test_teacher_assignments.py#L64) | HTTP 401, assertion đòi 201. | FAIL |
| UT-434 | theo setUp / TeacherAssignmentTests | [test_schedule_changes_and_history_deletion_protected](../../backend/tests/test_teacher_assignments.py#L131) | HTTP 401, assertion đòi 201. | FAIL |
| UT-435 | theo setUp / TeacherAssignmentTests | [test_search_filters_pagination_and_literal_wildcards](../../backend/tests/test_teacher_assignments.py#L113) | HTTP 401, assertion đòi 201. | FAIL |
| UT-436 | student, teacher / TeacherAssignmentTests | [test_teacher_options_are_paginated_active_only_and_safe](../../backend/tests/test_teacher_assignments.py#L78) | HTTP 401, assertion đòi 201. | FAIL |
| UT-437 | theo setUp / TeacherAssignmentTests | [test_unique_indexes_reject_concurrent_direct_inserts_postgres](../../backend/tests/test_teacher_assignments.py#L239) | HTTP 401, assertion đòi 201. | FAIL |
| UT-438 | theo setUp / TeacherAssignmentTests | [test_validation_and_not_found](../../backend/tests/test_teacher_assignments.py#L165) | HTTP 401, assertion đòi 201. | FAIL |
