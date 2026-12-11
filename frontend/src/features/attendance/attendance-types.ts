import type { ClassStatus, ShiftCode } from "@/features/admin/class-ui";

export type AttendanceSummary = {
  total_required: number | null; present: number | null; excused: number | null;
  absent: number | null; missing: number | null;
  excluded_attendance: number; unlinked_attendance: number; enrollment_scope_known: boolean;
  attendance_rate: number | null;
  warning_level: "good" | "attention" | "warning" | "not_evaluated";
  data_status: "complete" | "no_data" | "incomplete";
  data_issues: ("invalid_enrollment_history" | "missing_enrollment_history" | "missing_attendance")[];
};

export type ClassAttendanceSummary = {
  class_id: string; class_name: string; course_id: string; course_name: string; class_status: ClassStatus;
  teacher_id: string | null; teacher_name: string | null;
  teacher_source: "current_assignment" | "last_confirmed_session" | null;
  current_enrollments: number; historical_students: number; confirmed_sessions: number;
  attendance: AttendanceSummary;
};
export type ClassAttendanceList = { as_of: string; items: ClassAttendanceSummary[]; total: number };

export type StudentAttendanceSummary = {
  student_id: string; student_name: string; student_email: string;
  enrollment_id: string; enrollment_status: "active" | "cancelled" | null;
  enrolled_at: string | null; cancelled_at: string | null; enrollment_count: number;
  attendance: AttendanceSummary;
};
export type ClassAttendanceStudents = {
  as_of: string; class_summary: ClassAttendanceSummary; students_below_70: number;
  items: StudentAttendanceSummary[]; total: number;
};

export type AttendanceHistoryItem = {
  session_id: string; session_date: string; shift_code: ShiftCode; session_type: "regular" | "makeup";
  attendance_status: "present" | "excused" | "absent" | "missing"; note: string | null;
};
export type StudentAttendanceHistory = {
  as_of: string; class_summary: ClassAttendanceSummary; student: StudentAttendanceSummary;
  history_scope_complete: boolean; items: AttendanceHistoryItem[]; total: number;
};

export type TeacherAttendanceStudent = Pick<StudentAttendanceSummary, "student_id" | "student_name" | "enrollment_status" | "attendance">;
export type TeacherClassAttendanceStudents = Omit<ClassAttendanceStudents, "items"> & { items: TeacherAttendanceStudent[] };
export type TeacherAttendanceHistory = Omit<StudentAttendanceHistory, "student" | "items"> & {
  student: TeacherAttendanceStudent;
  items: (AttendanceHistoryItem & { start_time: string; end_time: string; room_name: string | null })[];
  status_counts: Record<AttendanceHistoryItem["attendance_status"], number>;
};
