// Shared types, labels and date helpers for staff scheduling screens.
// These helpers only format Backend data; every scheduling rule is still validated by the API.

export type ShiftCode = "evening_1" | "evening_2";
export type StudyPattern = "246" | "357";
export type SessionStatus = "scheduled" | "completed" | "cancelled";

/** One row of `GET /scheduling/classes`. */
export type SchedulingClass = {
  id: string;
  name: string;
  course_id: string;
  course_name: string;
  status: "pending" | "ongoing";
  teacher_id: string | null;
  teacher_name: string | null;
  study_pattern: StudyPattern;
  shift_code: ShiftCode;
  start_date: string | null;
  end_date: string | null;
  max_students: number;
  total_sessions: number | null;
  completed_sessions: number;
  scheduled_sessions: number;
  available_to_schedule: number | null;
  active_students: number;
  min_students: number;
  start_warning: string | null;
  can_schedule: boolean;
  unconfirmed_sessions: number;
};

export type RoomReasonCode = "AVAILABLE" | "ROOM_OCCUPIED" | "ROOM_TOO_SMALL" | "ROOM_UNAVAILABLE" | "CURRENT_ROOM" | "SLOT_INVALID";

/** One room of `GET /scheduling/room-options`. */
export type RoomOption = {
  room_id: string;
  room_name: string;
  capacity: number;
  available: boolean;
  reason_code: RoomReasonCode;
  detail: string | null;
};

export type RoomOptions = {
  slot_valid: boolean;
  slot_detail: string | null;
  slot_reason_code: string | null;
  items: RoomOption[];
};

/** One session of `GET /scheduling/week` (SessionResponse). */
export type WeekSession = {
  id: string;
  class_id: string;
  class_name: string;
  teacher_id: string;
  teacher_name: string;
  room_id: string;
  room_name: string;
  session_date: string;
  shift_code: ShiftCode;
  start_time: string;
  end_time: string;
  status: SessionStatus;
  makeup_for_session_id: string | null;
  confirmed_at?: string | null;
};

/** Backend eligibility is refreshed after writes and checked again under lock by each write API. */
export type ManagedSession = WeekSession & {
  class_status: "pending" | "ongoing" | "completed" | "cancelled";
  confirmed_at: string | null;
  cancellation_reason: string | null;
  cancellation_exception_reason: string | null;
  cancelled_at: string | null;
  cancellation_allowed: boolean;
  cancellation_requires_confirmation: boolean;
  cancellation_block_reason: string | null;
  room_change_allowed: boolean;
  room_change_block_reason: string | null;
  replacement_session_id: string | null;
  replacement_session_date: string | null;
};

export function sessionLabel(session: WeekSession): string {
  if (session.confirmed_at) return "Đã xác nhận giảng dạy";
  if (session.status === "completed") return "Hoàn thành (chưa có xác nhận)";
  return sessionStatusLabels[session.status];
}

export const patternLabels: Record<StudyPattern, string> = { "246": "Thứ 2, 4, 6", "357": "Thứ 3, 5, 7" };
export const shiftLabels: Record<ShiftCode, string> = { evening_1: "Ca 1 · 18:00–19:45", evening_2: "Ca 2 · 20:00–21:45" };
export const shiftShortLabels: Record<ShiftCode, string> = { evening_1: "Ca 1", evening_2: "Ca 2" };
export const classStatusLabels: Record<SchedulingClass["status"], string> = { pending: "Chờ mở", ongoing: "Đang học" };
export function teachingPhaseLabel(item: { status: "pending" | "ongoing" | "completed" | "cancelled"; start_date: string | null }, today: string): string {
  if (item.status === "completed") return "Đã kết thúc";
  if (item.status === "cancelled") return "Đã hủy";
  if (item.status === "ongoing" && item.start_date && today < item.start_date) return "Chuẩn bị giảng dạy";
  return classStatusLabels[item.status];
}

export function vietnamToday(at = Date.now()): string {
  return new Date(at + 7 * 60 * 60 * 1000).toISOString().slice(0, 10);
}
export const sessionStatusLabels: Record<SessionStatus, string> = { scheduled: "Đã lên lịch", completed: "Đã hoàn thành", cancelled: "Đã hủy" };

const weekdayLabels = ["Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7", "Chủ nhật"] as const;
// Day offsets from Monday for each fixed timetable (246 = Mon/Wed/Fri, 357 = Tue/Thu/Sat).
const patternOffsets: Record<StudyPattern, readonly number[]> = { "246": [0, 2, 4], "357": [1, 3, 5] };

const roomReasonFallback: Record<RoomReasonCode, string> = {
  AVAILABLE: "Có thể chọn",
  ROOM_OCCUPIED: "Đang có lớp khác sử dụng",
  ROOM_TOO_SMALL: "Không đủ sức chứa",
  ROOM_UNAVAILABLE: "Phòng đang ngừng hoạt động",
  CURRENT_ROOM: "Phòng hiện tại của buổi học",
  SLOT_INVALID: "Ngày và ca này không thể xếp",
};

export function localDate(value: Date): string {
  return `${value.getFullYear()}-${String(value.getMonth() + 1).padStart(2, "0")}-${String(value.getDate()).padStart(2, "0")}`;
}

/** Add days to a `YYYY-MM-DD` value; noon avoids daylight-saving edge cases. */
export function addDays(value: string, days: number): string {
  const date = new Date(`${value}T12:00:00`);
  date.setDate(date.getDate() + days);
  return localDate(date);
}

export function mondayOf(value: string): string {
  const date = new Date(`${value}T12:00:00`);
  return addDays(value, -((date.getDay() + 6) % 7));
}

export function formatDate(value: string): string {
  const [year, month, day] = value.split("-");
  return `${day}/${month}/${year}`;
}

export function weekdayLabel(value: string): string {
  return weekdayLabels[(new Date(`${value}T12:00:00`).getDay() + 6) % 7];
}

/** The class days of one week according to the fixed 246/357 timetable. */
export function classDays(weekStart: string, pattern: StudyPattern): string[] {
  return patternOffsets[pattern].map((offset) => addDays(weekStart, offset));
}

export function roomReason(option: RoomOption): string {
  return option.detail ?? roomReasonFallback[option.reason_code] ?? "Không thể chọn";
}

/** Read-only checks prefix their message with "Buổi 1:"; it means nothing outside a batch. */
export function withoutPosition(detail: string): string {
  return detail.replace(/^Buổi \d+:\s*/, "");
}

/** One row of `GET /class-sessions/{id}/room-changes` (newest first, read-only). */
export type RoomChange = {
  id: string;
  session_id: string;
  old_room_id: string;
  old_room_name: string;
  new_room_id: string;
  new_room_name: string;
  changed_by: string;
  changed_by_name: string;
  changed_at: string;
  reason: string;
  is_exception: boolean;
};

/** Body of `PATCH /class-sessions/{id}/room`. */
export type RoomChangeBody = { room_id: string; expected_room_id: string; reason: string };

const shiftStarts: Record<ShiftCode, string> = { evening_1: "18:00", evening_2: "20:00" };
const BUSINESS_OFFSET_MS = 7 * 60 * 60 * 1000; // Asia/Ho_Chi_Minh, no daylight saving

/** Start of a slot in business time, as epoch milliseconds. */
export function slotStartMs(date: string, shift: ShiftCode): number {
  return Date.parse(`${date}T${shiftStarts[shift]}:00+07:00`);
}

/** Format an API timestamp as `dd/mm/yyyy HH:mm` in business time, identically on server and browser. */
export function formatDateTime(iso: string): string {
  const local = new Date(Date.parse(iso) + BUSINESS_OFFSET_MS);
  const pad = (value: number) => String(value).padStart(2, "0");
  return `${pad(local.getUTCDate())}/${pad(local.getUTCMonth() + 1)}/${local.getUTCFullYear()} ${pad(local.getUTCHours())}:${pad(local.getUTCMinutes())}`;
}
