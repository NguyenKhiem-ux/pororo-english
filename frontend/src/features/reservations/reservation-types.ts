export type CourseReservation = {
  id: string; student_id: string; student_name: string; student_email: string; student_phone: string | null;
  course_id: string; course_name: string; request_id: string;
  original_enrollment_id: string; original_class_id: string; original_class_name: string; new_enrollment_id: string | null;
  status: "pending" | "active" | "rejected" | "resumed" | "closed";
  reason: string; completed_sessions_at_request: number; created_at: string;
  reviewed_by: string | null; reviewed_at: string | null; review_note: string | null;
  resumed_by: string | null; resumed_at: string | null;
  closed_by: string | null; closed_at: string | null; closure_reason: string | null;
  refund_required: boolean | null; refund_completed: boolean | null;
};
export type ReservationOption = {
  enrollment_id: string; class_id: string; class_name: string; course_name: string;
  completed_sessions: number; can_request: boolean; blockers: string[];
};
export type StudentReservations = { items: CourseReservation[]; total: number; options: ReservationOption[] };
export const reservationLabels = {
  pending: "Chờ xét duyệt bảo lưu", active: "Đang bảo lưu", rejected: "Đã từ chối bảo lưu", resumed: "Đã học trở lại", closed: "Đã kết thúc bảo lưu",
};
