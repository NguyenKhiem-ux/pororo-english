import type { EnglishClass } from "@/features/admin/class-ui";
import type { StudyPattern, ShiftCode } from "@/features/scheduling/schedule-utils";

export type RegistrationClassOption = Pick<EnglishClass, "id" | "name"> & Partial<Pick<EnglishClass, "course_id" | "course_name" | "status">>;

export type EnrollmentDropoutState = { is_dropped_out: boolean; dropped_out_at: string | null; dropped_out_by: string | null };
export type Enrollment = EnrollmentDropoutState & {
  id: string; request_id: string; student_id: string; student_name: string; student_email: string;
  class_id: string; class_name: string; status: "active" | "cancelled";
  enrolled_at: string; cancelled_at: string | null; cancelled_by: string | null;
};

export type History = {
  id: string; actor_name: string; action: string; from_status: string | null;
  to_status: string; related_class_id: string | null; note: string | null; created_at: string;
  old_study_pattern: StudyPattern | null; new_study_pattern: StudyPattern | null;
  old_shift_code: ShiftCode | null; new_shift_code: ShiftCode | null;
};

export type RegistrationRequest = {
  id: string; student_id: string; student_name: string; student_email: string; student_phone: string | null;
  requested_class_id: string | null; requested_class_name: string | null; requested_course_id: string;
  requested_course_name: string; course_id: string | null;
  study_pattern: StudyPattern | null; shift_code: ShiftCode | null;
  proposed_class_id: string | null; proposed_class_name: string | null;
  status: string; reviewer_name: string | null; reviewed_at: string | null;
  created_at: string; history: History[];
};

export const statusLabels: Record<string, string> = {
  pending: "Chờ xét duyệt",
  awaiting_student_confirmation: "Chờ học viên xác nhận lớp thay thế",
  student_confirmed: "Học viên đã xác nhận, chờ duyệt",
  approved: "Đã ghi danh",
  rejected: "Đã từ chối",
  cancelled: "Đã hủy yêu cầu",
};

export function requestStatusLabel(status: string) {
  const label = statusLabels[status] ?? status;
  return ["awaiting_student_confirmation", "student_confirmed"].includes(status) ? `${label} (luồng cũ, tạm ngừng)` : label;
}
