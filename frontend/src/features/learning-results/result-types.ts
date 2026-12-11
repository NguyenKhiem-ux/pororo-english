import type { ClassStatus } from "@/features/admin/class-ui";

export type OutcomeStatus = "in_progress" | "not_evaluated" | "passed" | "failed";
export type TeachingIssue = "missing_session_target" | "session_count_mismatch" | "scheduled_sessions" | "unconfirmed_sessions" | "invalid_confirmed_sessions" | "attendance_conflict_sessions";
export type TeachingCompletion = {
  required_sessions: number | null; confirmed_sessions: number; scheduled_sessions: number;
  unconfirmed_sessions: number; invalid_confirmed_sessions: number; attendance_conflict_sessions: number;
  teaching_complete: boolean; issues: TeachingIssue[];
};
export type EvaluationProgress = {
  completed: number | null; total: number | null; completion_rate: number | null;
  status: "not_due" | "not_started" | "in_progress" | "complete" | "no_students" | "unknown";
};
export type ClassResultSummary = {
  class_id: string; class_name: string; course_id: string; course_name: string; class_status: ClassStatus;
  teacher_id: string | null; teacher_name: string | null; teacher_source: "current_assignment" | "last_confirmed_session" | null;
  passing_score: number | null; passing_score_source: "current_course" | "completion_snapshot"; passing_score_known: boolean;
  current_enrollments: number; historical_students: number; evaluation_students: number | null;
  evaluation_scope_known: boolean; evaluation_scope_at: string | null;
  teaching: TeachingCompletion; can_enter_final_score: boolean;
  midterm_progress: EvaluationProgress; final_progress: EvaluationProgress; comment_progress: EvaluationProgress;
  officially_evaluated: number | null; passed: number | null; failed: number | null; not_evaluated: number | null;
  pass_rate: number | null; missing_final_scores: number | null;
};
export type ResultClassList = { as_of: string; items: ClassResultSummary[]; total: number };
export type StudentResultSummary = {
  student_id: string; student_name: string; student_email: string; enrollment_id: string;
  enrollment_status: "active" | "cancelled" | null; enrolled_at: string | null; cancelled_at: string | null; enrollment_count: number;
  result_id: string | null; midterm_score: number | null; final_score: number | null; passing_score: number | null;
  comment: string | null; result_updated_at: string | null; outcome_status: OutcomeStatus;
  included_in_evaluation: boolean | null; has_midterm_score: boolean; has_final_score: boolean; has_comment: boolean;
};
export type ClassResultStudents = { as_of: string; class_summary: ClassResultSummary; items: StudentResultSummary[]; total: number };
export type ClassCompletionCheck = {
  as_of: string; class_summary: ClassResultSummary; can_complete_class: boolean;
  missing_final_students: { student_id: string; student_name: string; student_email: string; missing_final_reason: string | null }[];
  unexplained_missing_final_count: number;
  missing_final_scores_token: string | null; requires_missing_final_confirmation: boolean;
};
// Older result endpoints serialize Decimal scores as strings.
export type TeacherResult = { midterm_score: number | string | null; final_score: number | string | null; comment: string | null; missing_final_reason: string | null };
export type TeacherRosterFlags = {
  class_status: ClassStatus; can_edit_results: boolean; can_enter_final_score: boolean; final_score_entry_issues: TeachingIssue[];
};
