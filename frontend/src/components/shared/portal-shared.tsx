export type Session = {
  id: string; class_id: string; class_name: string; teacher_name: string; room_name: string;
  session_date: string; shift_code: "evening_1" | "evening_2"; start_time: string; end_time: string;
  status: "scheduled" | "completed" | "cancelled"; makeup_for_session_id: string | null;
  confirmed_at: string | null;
};
export const panelClass = "space-y-5 rounded-2xl border border-[#D6EAED] bg-white p-5 shadow-sm sm:p-7";
export const inputClass = "w-full rounded-lg border border-[#C8E3E9] bg-white px-3 py-2 text-[#173E51] focus:border-[#087F90] focus:outline-none";
export const outcomeLabels: Record<string, string> = { in_progress: "Đang học", not_evaluated: "Chưa đánh giá", passed: "Đạt", failed: "Không đạt" };
export const errorMessage = (error: unknown) => error instanceof Error ? error.message : "Không thể kết nối Backend";
