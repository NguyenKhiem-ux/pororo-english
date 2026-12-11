"use client";

import { useId, useRef, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Select, Textarea } from "@/components/ui/form-controls";
import { FormField } from "@/components/ui/form-field";
import { Modal } from "@/components/ui/modal";
import { focusRing } from "@/components/ui/styles";
import { patternLabels, shiftLabels, type StudyPattern, type ShiftCode } from "@/features/scheduling/schedule-utils";
import { apiRequest } from "@/lib/api/admin-api";
import { registrationError } from "./registration-request-dialog";
import type { RegistrationRequest } from "./registration-types";

export type DemandAction = "preferences" | "cancel" | "reject";
const labels = { preferences: "Điều chỉnh nguyện vọng", cancel: "Hủy yêu cầu", reject: "Từ chối yêu cầu" };

export function DemandActionDialog({ token, request, action, reservationId, onClose, onSuccess }: {
  token: string; request: RegistrationRequest; action: DemandAction; onClose: () => void; onSuccess: (message: string) => void;
  reservationId?: string;
}) {
  const [pattern, setPattern] = useState(request.study_pattern!);
  const [shift, setShift] = useState(request.shift_code!);
  const [note, setNote] = useState("");
  const [agreed, setAgreed] = useState(false);
  const [error, setError] = useState("");
  const [validating, setValidating] = useState(false);
  const [busy, setBusy] = useState(false);
  const saving = useRef(false);
  const formId = useId();
  const noteRef = useRef<HTMLTextAreaElement>(null);
  const agreeRef = useRef<HTMLInputElement>(null);
  const noteError = !note.trim() ? "Vui lòng nhập lý do." : Array.from(note.trim()).length > 500 ? "Lý do tối đa 500 ký tự." : "";
  const needsAgreement = action !== "reject";
  async function submit(event: FormEvent) {
    event.preventDefault();
    if (saving.current) return;
    setValidating(true);
    if (noteError) { noteRef.current?.focus(); return; }
    if (needsAgreement && !agreed) { agreeRef.current?.focus(); return; }
    saving.current = true; setBusy(true); setError("");
    try {
      await apiRequest(token, `/staff/registration-requests/${request.id}/${action}${reservationId ? `?reservation_id=${encodeURIComponent(reservationId)}` : ""}`, {
        method: action === "preferences" ? "PATCH" : "POST",
        body: JSON.stringify({ note: note.trim(), ...(needsAgreement ? { student_agreed: agreed } : {}),
          ...(action === "preferences" ? { study_pattern: pattern, shift_code: shift } : {}) }),
      });
      onSuccess(`${labels[action]} thành công`);
    } catch (failure) { setError(registrationError(failure)); }
    finally { saving.current = false; setBusy(false); }
  }
  return <Modal title={labels[action]} busy={busy} onClose={() => { if (!saving.current) onClose(); }} footer={<>
    <Button variant="secondary" disabled={busy} onClick={onClose}>Đóng</Button>
    <Button variant={action === "preferences" ? "primary" : "danger"} type="submit" form={formId} disabled={busy}>{busy ? "Đang lưu…" : labels[action]}</Button>
  </>}>
    <form id={formId} noValidate onSubmit={submit} className="space-y-4 text-sm">
      <div><p className="wrap-anywhere font-bold">{request.student_name}</p><p className="mt-1 wrap-anywhere">{request.requested_course_name}</p>
        <p className="mt-1 text-pororo-ink/75">{patternLabels[request.study_pattern!]} · {shiftLabels[request.shift_code!]}</p></div>
      <fieldset disabled={busy} className="space-y-4">
        {action === "preferences" && <>
          <p>Khóa học và thời gian đăng ký ban đầu được giữ nguyên.</p>
          <div className="grid gap-4 sm:grid-cols-2">
            <FormField id={`${formId}-pattern`} label="Lịch mong muốn" required><Select id={`${formId}-pattern`} value={pattern} onChange={(event) => setPattern(event.target.value as StudyPattern)}>
              {Object.entries(patternLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </Select></FormField>
            <FormField id={`${formId}-shift`} label="Ca mong muốn" required><Select id={`${formId}-shift`} value={shift} onChange={(event) => setShift(event.target.value as ShiftCode)}>
              {Object.entries(shiftLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </Select></FormField>
          </div>
        </>}
        <FormField id={`${formId}-note`} label="Lý do" required error={validating ? noteError : ""}>
          <Textarea ref={noteRef} id={`${formId}-note`} value={note} maxLength={500} required aria-invalid={validating && !!noteError} aria-describedby={validating && noteError ? `${formId}-note-error` : undefined} onChange={(event) => setNote(event.target.value)} />
        </FormField>
        {needsAgreement && <div>
          <label className="flex items-start gap-3"><input ref={agreeRef} type="checkbox" checked={agreed} aria-invalid={validating && !agreed} aria-describedby={validating && !agreed ? `${formId}-agreement-error` : undefined}
            className={`mt-1 size-4 shrink-0 accent-pororo-active ${focusRing}`} onChange={(event) => setAgreed(event.target.checked)} />
            <span>Tôi đã trao đổi và học viên đồng ý {action === "preferences" ? "thay đổi nguyện vọng" : "hủy yêu cầu"}.</span></label>
          {validating && !agreed && <p id={`${formId}-agreement-error`} role="alert" className="mt-2 text-red-800">Vui lòng xác nhận đã trao đổi và được học viên đồng ý.</p>}
        </div>}
        {action !== "preferences" && <p className="text-pororo-ink/75">Thao tác chỉ áp dụng cho yêu cầu chưa được ghi danh. Lịch sử được lưu và học viên có thể đăng ký khóa học khác.</p>}
      </fieldset>
      {error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-red-800">{error}</p>}
    </form>
  </Modal>;
}
