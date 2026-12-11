"use client";

import { useEffect, useId, useRef, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Input, Textarea } from "@/components/ui/form-controls";
import { FormField } from "@/components/ui/form-field";
import { Modal, ConfirmDialog } from "@/components/ui/modal";
import { apiRequest } from "@/lib/api/admin-api";
import ClassCompletionModal from "@/features/learning-results/class-completion-modal";
import { classError, dateLabel, infoClass, ScheduleSummary, useClassStartCheck, type EnglishClass } from "./class-ui";

type Progress = { completed_sessions: number; scheduled_sessions: number; unconfirmed_sessions: number };
export type ClassAction = "start" | "complete" | "cancel";

function useProgress(token: string, id: string, enabled: boolean) {
  const [data, setData] = useState<Progress | null>(null);
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    if (!enabled) return;
    const controller = new AbortController();
    apiRequest<Progress>(token, `/scheduling/classes/${id}/progress`, { signal: controller.signal })
      .then((value) => { if (!controller.signal.aborted) setData(value); })
      .catch((error) => { if (!controller.signal.aborted) setError(classError(error)); });
    return () => controller.abort();
  }, [token, id, enabled, revision]);
  return { data, error, reload: () => { setData(null); setError(""); setRevision((value) => value + 1); } };
}

type ClassActionProps = {
  token: string; item: EnglishClass; action: ClassAction; onClose: () => void; onConfirm: (confirmationToken?: string) => Promise<void>;
};
export function ClassActionModal(props: ClassActionProps) {
  if (props.action === "complete") return <ClassCompletionModal token={props.token} item={props.item} onClose={props.onClose} onConfirm={props.onConfirm} />;
  if (props.action === "cancel") return <ClassCancellationModal {...props} />;
  return <SimpleClassActionModal {...props} action={props.action} />;
}

function SimpleClassActionModal({ token, item, action, onClose, onConfirm }: Omit<ClassActionProps, "action"> & { action: "start" }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const saving = useRef(false);
  const allowed = item.status === "pending";
  const opening = useClassStartCheck(token, item.id, action === "start");
  const canConfirm = allowed && (action !== "start" || Boolean(opening.data?.can_start) && !opening.loading);
  const title = "Xác nhận khai giảng lớp";
  const label = "Khai giảng lớp";
  async function confirm() {
    if (!canConfirm || saving.current) return;
    saving.current = true; setBusy(true); setError("");
    try { await onConfirm(); } catch (error) { setError(classError(error)); }
    finally { saving.current = false; setBusy(false); }
  }
  return <ConfirmDialog size="compact" title={title} busy={busy} onClose={onClose} onConfirm={confirm} confirmDisabled={!canConfirm} confirmVariant="primary" confirmLabel={busy ? "Đang xử lý…" : label}>
    <div className="space-y-4 text-sm leading-relaxed">
      <div><p className="font-bold">{item.name}</p><p className="mt-1 text-pororo-ink/75">{item.course_name}</p></div>
      {action === "start" && <><ScheduleSummary pattern={item.study_pattern} shift={item.shift_code} />
        {opening.loading && <p role="status">Đang kiểm tra điều kiện khai giảng…</p>}
        {opening.error && <p role="alert">{opening.error}</p>}
        {opening.data && <><dl className="grid gap-3 sm:grid-cols-2">{[
          ["Giáo viên phụ trách", opening.data.teacher_name ?? "Chưa phân công hợp lệ"],
          ["Sĩ số hiện tại / Tối thiểu", `${opening.data.active_students}/${opening.data.min_students}`],
          ["Ngày khai giảng dự kiến", dateLabel(opening.data.opening_date)],
          ["Bắt đầu giảng dạy dự kiến", dateLabel(opening.data.teaching_start_date)],
          ["Kết thúc dự kiến", dateLabel(opening.data.expected_end_date)],
        ].map(([name, value]) => <div key={name}><dt className="text-xs text-pororo-ink/70">{name}</dt><dd className="font-semibold">{value}</dd></div>)}</dl>
          {opening.data.blockers.length > 0 && <ul className="list-disc space-y-1 pl-5 text-amber-800">{opening.data.blockers.map((reason) => <li key={reason}>{reason}</li>)}</ul>}
        </>}
        <Button variant="secondary" disabled={busy || opening.loading} onClick={opening.reload}>Kiểm tra lại điều kiện</Button>
        <p className={infoClass}>Sau khi khai giảng có thể lập lịch ngay, với ngày học từ ngày bắt đầu giảng dạy trở đi. Backend tính lại ngày và kiểm tra sĩ số, giáo viên, lịch cũ khi xác nhận; không tự tạo buổi học hoặc giữ phòng.</p>
      </>}
      {error && <p role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-red-800">{error}</p>}
      {busy && <p role="status">Đang gửi yêu cầu đến Backend…</p>}
    </div>
  </ConfirmDialog>;
}

function ClassCancellationModal({ token, item, onClose, onConfirm }: ClassActionProps) {
  const [check, setCheck] = useState<{ active_students: number; affected_requests: number; course_active: boolean; can_cancel: boolean; blockers: string[] } | null>(null);
  const [reason, setReason] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const saving = useRef(false);
  useEffect(() => {
    const controller = new AbortController();
    apiRequest<NonNullable<typeof check>>(token, `/admin/classes/${item.id}/cancellation-check`, { signal: controller.signal })
      .then((data) => { if (!controller.signal.aborted) setCheck(data); })
      .catch((error) => { if (!controller.signal.aborted) setError(classError(error)); });
    return () => controller.abort();
  }, [token, item.id]);
  async function confirm() {
    if (!check?.can_cancel || saving.current) return;
    if (!reason.trim()) { setError("Vui lòng nhập lý do hủy lớp."); return; }
    saving.current = true; setBusy(true); setError("");
    try { await onConfirm(reason.trim()); } catch (error) { setError(classError(error)); }
    finally { saving.current = false; setBusy(false); }
  }
  return <ConfirmDialog title="Xác nhận hủy lớp" busy={busy} onClose={onClose} onConfirm={confirm} confirmDisabled={!check?.can_cancel} confirmVariant="danger" confirmLabel={busy ? "Đang hủy…" : "Hủy lớp"}>
    <div className="space-y-4 text-sm leading-relaxed">
      <p className="font-bold">{item.name}</p><p>{item.course_name}</p>
      {!check && !error && <p role="status">Đang kiểm tra ảnh hưởng…</p>}
      {check && <><p>Sĩ số: <strong>{check.active_students}/{item.max_students}</strong> học viên. {check.affected_requests} yêu cầu bị ảnh hưởng.</p>
        <p className={infoClass}>{check.course_active ? "Khóa học còn hoạt động: học viên trở lại chờ xếp lớp với ngày đăng ký và nguyện vọng ban đầu; không cần đăng ký lại." : "Khóa học đã ngừng hoạt động: yêu cầu đăng ký kết thúc, học viên có thể đăng ký khóa khác."} Lịch sử lớp và ghi danh được giữ nguyên. Mã lớp không được cấp lại.</p>
        {check.blockers.map((message) => <p key={message} role="alert" className="text-red-800">{message}</p>)}
      </>}
      <FormField id="class-cancellation-reason" label="Lý do hủy lớp" required>
        <Textarea id="class-cancellation-reason" required maxLength={500} disabled={busy} value={reason} onChange={(event) => { setReason(event.target.value); setError(""); }} />
      </FormField>
      {error && <p role="alert" className="text-red-800">{error}</p>}
    </div>
  </ConfirmDialog>;
}

export function SessionTargetModal({ token, item, onClose, onSubmit }: {
  token: string; item: EnglishClass; onClose: () => void; onSubmit: (target: number) => Promise<void>;
}) {
  const progress = useProgress(token, item.id, true);
  const [value, setValue] = useState("");
  const [error, setError] = useState("");
  const [serverError, setServerError] = useState("");
  const [busy, setBusy] = useState(false);
  const saving = useRef(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const formId = useId();
  const reserved = progress.data ? progress.data.completed_sessions + progress.data.scheduled_sessions + progress.data.unconfirmed_sessions : null;
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (saving.current || reserved === null || item.status === "completed" || item.total_sessions_snapshot !== null) return;
    if (!/^\d+$/.test(value) || Number(value) < 1 || Number(value) > 2147483647) { setError("Nhập số nguyên dương, tối đa 2.147.483.647."); inputRef.current?.focus(); return; }
    if (Number(value) < reserved) { setError(`Chỉ tiêu không thể thấp hơn ${reserved} buổi đã chiếm suất.`); inputRef.current?.focus(); return; }
    saving.current = true; setBusy(true); setServerError("");
    try { await onSubmit(Number(value)); } catch (error) { setServerError(classError(error)); }
    finally { saving.current = false; setBusy(false); }
  }
  return <Modal size="compact" title="Bổ sung chỉ tiêu số buổi" busy={busy} onClose={onClose} footer={<>
    <Button variant="secondary" disabled={busy} onClick={onClose}>Hủy</Button><Button type="submit" form={formId} disabled={busy || reserved === null}>{busy ? "Đang lưu..." : "Lưu chỉ tiêu"}</Button>
  </>}>
    <form id={formId} onSubmit={submit} noValidate className="space-y-4 text-sm">
      <p className="font-bold">{item.name}</p>
      <FormField id="class-target" label="Số buổi mục tiêu" required error={error}>
        <Input ref={inputRef} id="class-target" type="number" min={1} max={2147483647} step={1} required disabled={busy || reserved === null} value={value} onChange={(event) => { setValue(event.target.value); setError(""); setServerError(""); }} aria-invalid={Boolean(error)} aria-describedby={error ? "class-target-error" : "target-note"} />
      </FormField>
      <p id="target-note" className={infoClass}>Chỉ tiêu phải là số nguyên dương, không nhỏ hơn số buổi đã chiếm suất{reserved !== null ? ` (${reserved} buổi)` : ""}. Backend kiểm tra lại khi lưu.</p>
      {reserved === null && !progress.error && <p role="status">Đang tải số buổi hiện có...</p>}
      {progress.error && <><p role="alert" className="text-red-700">{progress.error}</p><Button variant="secondary" onClick={progress.reload}>Thử lại</Button></>}
      {serverError && <p role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-red-800">{serverError}</p>}
    </form>
  </Modal>;
}
