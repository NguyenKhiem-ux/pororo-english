// Sample data for the Consultant room-change Preview only. Never import this into an official screen.
import { slotStartMs, type RoomChange, type RoomOption, type RoomOptions, type WeekSession } from "@/features/scheduling/schedule-utils";

export type PreviewSession = WeekSession & { cancellation_reason: string | null };
export type PreviewServer = { sessions: PreviewSession[]; history: Record<string, RoomChange[]> };

/** Simulated clock: Monday 23/11/2026 19:00, so Monday shift 1 has started and shift 2 has not. */
export const PREVIEW_NOW = Date.parse("2026-11-23T19:00:00+07:00");
export const PREVIEW_WEEK = "2026-11-23";
export const previewUser = { full_name: "Trần Thu Hà", email: "consultant.preview@demo.pororo.example.com", role: "consultant" };

type PreviewRoom = { id: string; name: string; capacity: number; status: "active" | "inactive" };
const rooms: PreviewRoom[] = [
  { id: "room-p101", name: "P101", capacity: 25, status: "active" },
  { id: "room-p102", name: "P102", capacity: 30, status: "active" },
  { id: "room-p103", name: "P103", capacity: 12, status: "active" },
  { id: "room-p104", name: "P104", capacity: 30, status: "inactive" },
  { id: "room-p105", name: "P105", capacity: 30, status: "active" },
  { id: "room-p106", name: "P106", capacity: 20, status: "active" },
];
const roomName = (id: string) => rooms.find((room) => room.id === id)?.name ?? id;

const classes: Record<string, { name: string; max: number; teacher: string }> = {
  "class-ielts": { name: "IELTS 6.5 Tối 246", max: 20, teacher: "Nguyễn Minh Anh" },
  "class-kids": { name: "Kids Tối 246", max: 10, teacher: "Võ Hoàng Long" },
  "class-toeic": { name: "TOEIC 550 Tối 357", max: 18, teacher: "Lê Quốc Bảo" },
  "class-gt": { name: "Giao tiếp cơ bản 246", max: 15, teacher: "Phạm Thu Trang" },
  "class-b1": { name: "Luyện thi B1 246", max: 20, teacher: "Đặng Gia Huy" },
};

function session(id: string, classId: string, date: string, shift: WeekSession["shift_code"], roomId: string, status: WeekSession["status"] = "scheduled", cancellation: string | null = null): PreviewSession {
  const item = classes[classId];
  return {
    id, class_id: classId, class_name: item.name, teacher_id: `teacher-${classId}`, teacher_name: item.teacher,
    room_id: roomId, room_name: roomName(roomId), session_date: date, shift_code: shift,
    start_time: shift === "evening_1" ? "18:00:00" : "20:00:00", end_time: shift === "evening_1" ? "19:45:00" : "21:45:00",
    status, makeup_for_session_id: null, cancellation_reason: cancellation,
  };
}

function change(id: string, sessionId: string, from: string, to: string, by: string, at: string, reason: string, exception = false): RoomChange {
  return {
    id, session_id: sessionId, old_room_id: from, old_room_name: roomName(from), new_room_id: to, new_room_name: roomName(to),
    changed_by: `user-${by}`, changed_by_name: by, changed_at: at, reason, is_exception: exception,
  };
}

export function initialPreviewServer(): PreviewServer {
  return {
    sessions: [
      session("s-ielts-mon", "class-ielts", "2026-11-23", "evening_1", "room-p101"),
      session("s-kids-mon", "class-kids", "2026-11-23", "evening_2", "room-p103"),
      session("s-toeic-tue", "class-toeic", "2026-11-24", "evening_2", "room-p105"),
      session("s-ielts-wed", "class-ielts", "2026-11-25", "evening_1", "room-p101"),
      session("s-gt-wed", "class-gt", "2026-11-25", "evening_1", "room-p102"),
      session("s-b1-wed", "class-b1", "2026-11-25", "evening_1", "room-p106"),
      session("s-b1-fri", "class-b1", "2026-11-27", "evening_1", "room-p105", "cancelled", "Giáo viên báo ốm"),
    ],
    history: {
      "s-ielts-mon": [change("h-1", "s-ielts-mon", "room-p106", "room-p101", "Admin Pororo", "2026-11-23T11:05:00Z", "Phòng P106 mất điện đầu giờ; chuyển lớp sang P101.", true)],
      "s-toeic-tue": [
        change("h-3", "s-toeic-tue", "room-p101", "room-p105", "Trần Thu Hà", "2026-11-22T03:12:00Z", "Phòng P101 được dùng cho buổi kiểm tra đầu vào tối 24/11."),
        change("h-2", "s-toeic-tue", "room-p104", "room-p101", "Lê Văn Nam", "2026-11-20T09:40:00Z", "Phòng P104 ngừng hoạt động để sửa máy lạnh."),
      ],
    },
  };
}

export function previewStarted(item: Pick<WeekSession, "session_date" | "shift_code">): boolean {
  return PREVIEW_NOW >= slotStartMs(item.session_date, item.shift_code);
}

/** Mirrors `GET /scheduling/room-options?purpose=room_change` for the sample data. */
export function previewRoomOptions(server: PreviewServer, sessionId: string): RoomOptions {
  const target = server.sessions.find((item) => item.id === sessionId);
  if (!target) throw new Error("Không tìm thấy buổi học");
  const cls = classes[target.class_id];
  let slotDetail: string | null = null;
  let slotCode: string | null = null;
  if (target.status !== "scheduled") { slotCode = "SESSION_NOT_SCHEDULED"; slotDetail = "Chỉ buổi đang lên lịch mới được đổi phòng"; }
  else if (previewStarted(target)) { slotCode = "SLOT_STARTED"; slotDetail = "Đã qua giờ bắt đầu; cần Admin xử lý ngoại lệ"; }
  const occupied = new Map(server.sessions
    .filter((item) => item.id !== target.id && item.status !== "cancelled" && item.session_date === target.session_date && item.shift_code === target.shift_code)
    .map((item) => [item.room_id, item.class_name]));
  const items: RoomOption[] = rooms
    .map((room) => {
      const base = { room_id: room.id, room_name: room.name, capacity: room.capacity };
      if (room.id === target.room_id) return { ...base, available: false, reason_code: "CURRENT_ROOM", detail: "Phòng hiện tại của buổi học" };
      if (room.status !== "active") return { ...base, available: false, reason_code: "ROOM_UNAVAILABLE", detail: "Phòng đang ngừng hoạt động" };
      if (occupied.has(room.id)) return { ...base, available: false, reason_code: "ROOM_OCCUPIED", detail: `Đang được lớp ${occupied.get(room.id)} sử dụng` };
      if (room.capacity < cls.max) return { ...base, available: false, reason_code: "ROOM_TOO_SMALL", detail: `Cần ít nhất ${cls.max} chỗ` };
      if (slotDetail) return { ...base, available: false, reason_code: "SLOT_INVALID", detail: slotDetail };
      return { ...base, available: true, reason_code: "AVAILABLE", detail: null };
    });
  return { slot_valid: slotDetail === null, slot_detail: slotDetail, slot_reason_code: slotCode, items };
}

/** A free room other than the excluded ones, used to simulate a change made by another person. */
export function previewOtherFreeRoom(server: PreviewServer, sessionId: string, exclude: string[]): string | null {
  return previewRoomOptions(server, sessionId).items.find((item) => item.available && !exclude.includes(item.room_id))?.room_id ?? null;
}

export function previewRoomName(id: string): string {
  return roomName(id);
}

/** Another class used to simulate a room taken by a second consultant. */
export function previewRivalSession(target: PreviewSession, roomId: string): PreviewSession {
  return { ...session(`rival-${roomId}-${target.id}`, "class-b1", target.session_date, target.shift_code, roomId), class_name: "Luyện thi B1 246 (lớp bổ sung)" };
}
