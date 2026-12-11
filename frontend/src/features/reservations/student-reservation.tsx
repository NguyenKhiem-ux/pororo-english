"use client";

import { useId, useRef, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/form-controls";
import { FormField } from "@/components/ui/form-field";
import { Modal } from "@/components/ui/modal";
import { apiRequest } from "@/lib/api/admin-api";
import { registrationError } from "@/features/registration/registration-request-dialog";
import { reservationLabels, type CourseReservation, type ReservationOption } from "./reservation-types";

export function ReservationBadge({ reservation }: { reservation: CourseReservation }) {
  const color = reservation.status === "rejected" ? "bg-red-100 text-red-800" : ["pending", "active"].includes(reservation.status) ? "bg-amber-100 text-amber-800" : "bg-slate-100 text-slate-700";
  return <span className={`inline-flex rounded-full px-3 py-1 text-xs font-semibold ${color}`}>{reservationLabels[reservation.status]}</span>;
}

export function ReservationNotice({ reservation }: { reservation: CourseReservation }) {
  return <div className="space-y-2 rounded-lg border border-pororo-border bg-pororo-content p-3 text-sm">
    <ReservationBadge reservation={reservation} />
    {reservation.status === "pending" && <p>Trong khi chờ xét duyệt, bạn vẫn thuộc lớp và tham gia học tập bình thường.</p>}
    {reservation.status === "active" && <p>Bạn đang bảo lưu khóa học. Khi muốn học lại, vui lòng liên hệ tư vấn viên; không cần đăng ký lại. Bảo lưu không tự hết hạn.</p>}
    {reservation.status === "rejected" && <p className="whitespace-pre-wrap wrap-anywhere">Lý do từ chối: {reservation.review_note}</p>}
    {reservation.status === "closed" && <p className="whitespace-pre-wrap wrap-anywhere">Lý do kết thúc: {reservation.closure_reason}</p>}
    {reservation.status === "resumed" && <p>Đã ghi danh học lại từ đầu. Xem lớp mới trong Lớp học của tôi.</p>}
  </div>;
}

export function StudentReservationModal({ token, option, onClose, onSent }: {
  token: string; option: ReservationOption; onClose: () => void; onSent: () => void;
}) {
  const [reason, setReason] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const saving = useRef(false);
  const reasonRef = useRef<HTMLTextAreaElement>(null);
  const formId = useId();
  async function submit(event: FormEvent) {
    event.preventDefault();
    if (saving.current) return;
    if (!reason.trim()) { setError("Vui lòng nhập lý do bảo lưu."); reasonRef.current?.focus(); return; }
    saving.current = true; setBusy(true); setError("");
    try {
      await apiRequest(token, "/student/course-reservations", { method: "POST", body: JSON.stringify({ enrollment_id: option.enrollment_id, reason: reason.trim() }) });
      onSent();
    } catch (cause) { setError(registrationError(cause)); }
    finally { saving.current = false; setBusy(false); }
  }
  return <Modal title="Yêu cầu bảo lưu khóa học" busy={busy} onClose={onClose} footer={<>
    <Button variant="secondary" disabled={busy} onClick={onClose}>Đóng</Button>
    <Button type="submit" form={formId} disabled={busy}>{busy ? "Đang gửi…" : "Gửi yêu cầu bảo lưu"}</Button>
  </>}>
    <form id={formId} noValidate onSubmit={submit} className="space-y-4 text-sm">
      <p className="wrap-anywhere font-bold">{option.course_name}</p><p className="wrap-anywhere">{option.class_name}</p>
      <p>Lớp đã hoàn thành: <strong>{option.completed_sessions} buổi</strong>.</p>
      <p className="rounded-lg bg-pororo-content p-3">Điều kiện được kiểm tra khi gửi yêu cầu. Trong thời gian chờ xét duyệt, bạn vẫn học và được điểm danh bình thường.</p>
      <FormField id="reservation-reason" label="Lý do bảo lưu" required>
        <Textarea ref={reasonRef} id="reservation-reason" required maxLength={500} disabled={busy} value={reason} onChange={(event) => { setReason(event.target.value); setError(""); }} />
      </FormField>
      {error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-red-800">{error}</p>}
    </form>
  </Modal>;
}
