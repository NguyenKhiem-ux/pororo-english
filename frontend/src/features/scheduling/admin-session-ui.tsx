"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/form-controls";
import { FormField } from "@/components/ui/form-field";
import { Modal } from "@/components/ui/modal";
import { ApiError, apiRequest } from "@/lib/api/admin-api";
import { formatDate, formatDateTime, shiftLabels, slotStartMs, weekdayLabel, type ManagedSession } from "./schedule-utils";

export const sessionStates = {
  scheduled: { label: "Đã lên lịch", tone: "bg-green-100 text-green-800" },
  awaiting: { label: "Chờ xác nhận", tone: "bg-amber-100 text-amber-800" },
  cancelled: { label: "Đã hủy", tone: "bg-red-100 text-red-800" },
  taught: { label: "Đã giảng dạy", tone: "bg-purple-100 text-purple-800" },
  review: { label: "Cần kiểm tra", tone: "bg-amber-100 text-amber-800" },
};
export type SessionState = keyof typeof sessionStates;
export const classLabels = { pending: "Chờ mở", ongoing: "Đang học", completed: "Đã kết thúc", cancelled: "Đã hủy" };
const errorClass = "rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800";

export function vietnamToday(at = Date.now()): string {
  return new Date(at + 7 * 60 * 60 * 1000).toISOString().slice(0, 10);
}

export function sessionState(item: ManagedSession, at: number): SessionState {
  if (item.status === "cancelled") return "cancelled";
  if (item.confirmed_at) return "taught";
  if (item.status === "completed") return "review";
  if (at >= Date.parse(`${item.session_date}T${item.end_time}+07:00`)) {
    return item.class_status === "ongoing" ? "awaiting" : "review";
  }
  return "scheduled";
}

export function sessionWarning(item: ManagedSession, at: number): string | null {
  if (item.status === "cancelled" || item.confirmed_at) return null;
  if (item.class_status === "pending") return at >= slotStartMs(item.session_date, item.shift_code)
    ? "Buổi đã đến giờ nhưng lớp vẫn Chờ mở; cần kiểm tra, chưa được điểm danh hoặc xác nhận giảng dạy."
    : "Lớp Chờ mở; chưa được điểm danh hoặc xác nhận giảng dạy.";
  if (item.status === "completed") return "Dữ liệu hoàn thành cũ chưa có xác nhận giảng dạy; cần kiểm tra.";
  if (sessionState(item, at) === "review") return "Lớp đã kết thúc nhưng buổi chưa có xác nhận giảng dạy; cần kiểm tra.";
  if (sessionState(item, at) === "awaiting") return "Đã qua giờ kết thúc, chưa xác nhận giảng dạy.";
  if (at >= slotStartMs(item.session_date, item.shift_code)) return "Đang trong giờ học; chưa đến giờ xác nhận giảng dạy.";
  return null;
}

export function SessionBadge({ item, at, label }: { item: ManagedSession; at: number; label?: string }) {
  const state = sessionStates[sessionState(item, at)];
  return <span className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 py-1 text-xs font-semibold ${state.tone}`}>
    <span aria-hidden="true" className="h-1.5 w-1.5 rounded-full bg-current" />{label ?? state.label}
  </span>;
}

export function SessionSummary({ item }: { item: ManagedSession }) {
  return <dl className="grid gap-x-5 gap-y-3 rounded-lg bg-pororo-content p-4 text-sm sm:grid-cols-2">
    {[
      ["Lớp học", item.class_name], ["Trạng thái lớp", classLabels[item.class_status]],
      ["Ngày học", `${weekdayLabel(item.session_date)}, ${formatDate(item.session_date)}`], ["Ca học", shiftLabels[item.shift_code]],
      ["Giáo viên", item.teacher_name], ["Phòng thực tế", item.room_name],
    ].map(([label, value]) => <div key={label} className="min-w-0"><dt className="text-xs text-pororo-ink/75">{label}</dt><dd className="mt-1 break-words font-semibold">{value}</dd></div>)}
  </dl>;
}

export function canCancelSession(item: ManagedSession, at: number, role: "admin" | "consultant"): boolean {
  return item.cancellation_allowed && (role === "admin" || at < Date.parse(`${item.session_date}T${item.end_time}+07:00`));
}

export function SessionDetails({ item, at, role = "admin", onClose }: { item: ManagedSession; at: number; role?: "admin" | "consultant"; onClose: () => void }) {
  const warning = sessionWarning(item, at);
  return <Modal title="Chi tiết buổi học" onClose={onClose} footer={<Button variant="secondary" onClick={onClose}>Đóng</Button>}>
    <div className="space-y-4 text-sm">
      <SessionSummary item={item} />
      <div className="flex flex-wrap items-center gap-3"><span>{item.makeup_for_session_id ? "Buổi học bù" : "Buổi chính khóa"}</span><SessionBadge item={item} at={at} /></div>
      {warning && <p className="rounded-lg bg-amber-50 p-3 text-amber-800">{warning}</p>}
      {item.confirmed_at && <p>Đã xác nhận giảng dạy: {formatDateTime(item.confirmed_at)}</p>}
      {item.cancellation_reason && <p className="whitespace-pre-wrap break-words">Lý do hủy: {item.cancellation_reason}</p>}
      {item.cancelled_at && <p>Thời điểm hủy: {formatDateTime(item.cancelled_at)}</p>}
      {item.cancellation_exception_reason && <p className="whitespace-pre-wrap break-words">Thông tin hủy ngoại lệ: {item.cancellation_exception_reason}</p>}
      {item.makeup_for_session_id && <p className="break-all">Học bù cho buổi: {item.makeup_for_session_id}</p>}
      {item.replacement_session_id && <p className="break-all">Buổi thay thế: {item.replacement_session_id}{item.replacement_session_date ? ` · ${formatDate(item.replacement_session_date)}` : ""}. Nếu buổi bù bị hủy, chọn chính buổi bù đó để xếp tiếp.</p>}
      {!item.room_change_allowed && <p className="text-pororo-ink/75">Đổi phòng: {item.room_change_block_reason ?? "Không đủ điều kiện; hãy tải lại lịch."}</p>}
      {role === "consultant" && item.room_change_allowed && at >= slotStartMs(item.session_date, item.shift_code) && <p className="text-pororo-ink/75">Đổi phòng: chỉ được thực hiện trước giờ bắt đầu; cần Admin xử lý trường hợp đã qua giờ.</p>}
      {!canCancelSession(item, at, role) && <p className="text-pororo-ink/75">Hủy buổi: {item.cancellation_block_reason ?? (role === "consultant" && at >= Date.parse(`${item.session_date}T${item.end_time}+07:00`) ? "Đã qua giờ kết thúc; chỉ Admin được xử lý ngoại lệ." : "Không đủ điều kiện; hãy tải lại lịch.")}</p>}
      {role === "consultant" && item.status === "cancelled" && !item.replacement_session_id && item.class_status !== "ongoing" && <p className="text-pororo-ink/75">Xếp học bù: {item.class_status === "pending" ? "cần Admin khai giảng lớp trước khi xếp buổi bù mới." : "lớp đã kết thúc."}</p>}
    </div>
  </Modal>;
}

export function CancelSessionModal({ token, item, at, role = "admin", onClose, onSaved, onReload }: {
  token: string; item: ManagedSession; at: number; role?: "admin" | "consultant"; onClose: () => void; onSaved: () => void; onReload: () => void;
}) {
  const [reason, setReason] = useState("");
  const [notHeld, setNotHeld] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [reasonError, setReasonError] = useState("");
  const submitting = useRef(false);
  const errorRef = useRef<HTMLParagraphElement>(null);
  const reasonRef = useRef<HTMLTextAreaElement>(null);
  const requiresConfirmation = item.cancellation_requires_confirmation || at >= slotStartMs(item.session_date, item.shift_code);
  const afterEnd = at >= Date.parse(`${item.session_date}T${item.end_time}+07:00`);
  const cancellationAllowed = canCancelSession(item, at, role);
  const blockedReason = item.cancellation_block_reason ?? (role === "consultant" && afterEnd ? "Đã qua giờ kết thúc; chỉ Admin được xử lý ngoại lệ." : "Buổi học không thể hủy.");
  useEffect(() => { if (error) errorRef.current?.focus(); }, [error]);

  async function cancel(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting.current) return;
    if (!cancellationAllowed) { setError(blockedReason); return; }
    const trimmed = reason.trim();
    if (trimmed.length < 5 || trimmed.length > 500) { setReasonError("Lý do hủy cần từ 5 đến 500 ký tự."); reasonRef.current?.focus(); return; }
    if (requiresConfirmation && !notHeld) { setError("Phải xác nhận buổi học thực tế chưa diễn ra."); return; }
    submitting.current = true; setSaving(true); setError(""); setReasonError("");
    try {
      await apiRequest(token, `/class-sessions/${item.id}/cancel`, {
        method: "POST", body: JSON.stringify({ reason: trimmed, confirm_not_held: notHeld }),
      });
      onSaved();
    } catch (failure) {
      const detail = failure instanceof Error ? failure.message : "Không thể hủy buổi học.";
      setError(`${detail} Lý do và lựa chọn đã nhập được giữ nguyên.`);
      if (failure instanceof ApiError && failure.status === 409) onReload();
    } finally { submitting.current = false; setSaving(false); }
  }

  return <Modal title={role === "consultant" && afterEnd ? "Chưa thể hủy buổi học" : requiresConfirmation ? afterEnd ? "Hủy buổi học ngoại lệ" : "Hủy buổi học khẩn cấp" : "Hủy buổi học"} busy={saving} onClose={onClose} footer={<>
    <Button variant="secondary" disabled={saving} onClick={onClose}>Đóng</Button>
    <Button variant="danger" type="submit" form="admin-cancel-session" disabled={saving || !cancellationAllowed}>{saving ? "Đang hủy…" : "Xác nhận hủy"}</Button>
  </>}>
    <form id="admin-cancel-session" onSubmit={cancel} className="space-y-4">
      <SessionSummary item={item} />
      <p className="rounded-lg bg-amber-50 p-3 text-sm text-amber-800">Buổi đã hủy không được tính vào số buổi hoàn thành. Hệ thống giữ lịch sử và không tự tạo buổi học bù.</p>
      {requiresConfirmation && <p className="text-sm text-pororo-ink/75">{afterEnd ? role === "admin" ? "Ngoại lệ Admin sau giờ kết thúc." : "Tư vấn viên không được hủy sau giờ kết thúc." : "Hủy khẩn cấp trong giờ học."} Lý do và xác nhận thực tế chưa giảng dạy được lưu vết.</p>}
      <FormField id="admin-cancel-reason" label="Lý do hủy" required error={reasonError}>
        <Textarea ref={reasonRef} id="admin-cancel-reason" name="reason" required rows={3} value={reason} disabled={saving || !cancellationAllowed} autoComplete="off"
          aria-invalid={Boolean(reasonError)} aria-describedby={`admin-cancel-count${reasonError ? " admin-cancel-reason-error" : ""}`}
          onChange={(event) => { setReason(event.target.value); setReasonError(""); }} />
        <p id="admin-cancel-count" className="text-right text-xs text-pororo-ink/75">{reason.trim().length}/500 ký tự · tối thiểu 5</p>
      </FormField>
      {requiresConfirmation && <label className="flex items-start gap-3 text-sm font-semibold">
        <input type="checkbox" name="confirm_not_held" required checked={notHeld} disabled={saving || !cancellationAllowed} onChange={(event) => setNotHeld(event.target.checked)} className="mt-0.5 h-4 w-4 accent-pororo-active" />
        Tôi xác nhận buổi học thực tế chưa diễn ra. Chưa điểm danh không có nghĩa là chưa giảng dạy.
      </label>}
      {!cancellationAllowed && <p role="alert" className={errorClass}>{blockedReason}</p>}
      {error && <p ref={errorRef} tabIndex={-1} role="alert" className={errorClass}>{error}</p>}
    </form>
  </Modal>;
}
