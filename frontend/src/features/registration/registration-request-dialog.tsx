"use client";

import { useEffect, useId, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/form-controls";
import { FormField } from "@/components/ui/form-field";
import { Modal } from "@/components/ui/modal";
import { AccountAvatar, dateLabel } from "@/features/admin/account-ui";
import { patternLabels, shiftLabels, statusLabels as classLabels, type ListedEnglishClass } from "@/features/admin/class-ui";
import { apiRequest, ApiError } from "@/lib/api/admin-api";
import { requestStatusLabel, statusLabels, type RegistrationRequest } from "./registration-types";

type Detail = RegistrationRequest & {
  requested_class: ListedEnglishClass | null;
  teacher_name: string | null;
  enrollment: { class_id: string; class_name: string; status: "active" | "cancelled"; enrolled_at: string } | null;
};
type Mode = "review" | "detail" | "history" | "reject";
const errorClass = "rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800";
const eventLabels: Record<string, string> = {
  dropout_marked: "Giáo viên đánh dấu bỏ học", dropout_reversed: "Giáo viên hoàn tác bỏ học",
  reservation_requested: "Gửi yêu cầu bảo lưu", reservation_approved: "Đã duyệt bảo lưu", reservation_rejected: "Đã từ chối bảo lưu", reservation_resumed: "Đã xếp lớp học lại", reservation_closed: "Đã kết thúc bảo lưu",
  class_cancelled: "Hủy lớp và cập nhật yêu cầu", course_deactivated: "Khóa học ngừng hoạt động — hủy yêu cầu",
  submit: "Học viên gửi yêu cầu đăng ký", approve: "Phê duyệt ghi danh", reject: "Từ chối yêu cầu đăng ký",
  assign: "Xếp lớp và ghi danh", adjust_preferences: "Điều chỉnh nguyện vọng", cancel: "Hủy yêu cầu theo thỏa thuận",
  propose: "Đề xuất lớp thay thế", confirm_proposal: "Học viên xác nhận lớp thay thế", reject_proposal: "Học viên từ chối lớp thay thế",
};
const timeLabel = (value: string) => new Intl.DateTimeFormat("vi-VN", {
  dateStyle: "short", timeStyle: "short", timeZone: "Asia/Ho_Chi_Minh",
}).format(new Date(value));

export function registrationError(error: unknown): string {
  if (error instanceof TypeError) return "Không kết nối được máy chủ. Vui lòng kiểm tra kết nối và thử lại.";
  if (error instanceof ApiError && error.status === 503) return "Hệ thống đang bận. Vui lòng thử lại; dữ liệu đang nhập được giữ nguyên.";
  if (error instanceof ApiError && error.status === 403) return "Bạn không có quyền thực hiện thao tác này.";
  return error instanceof Error ? error.message : "Không thể xử lý yêu cầu đăng ký. Vui lòng thử lại.";
}

export function RequestStatusBadge({ status, label, wrap = false }: { status: string; label?: string; wrap?: boolean }) {
  const color = status === "pending" ? "bg-amber-100 text-amber-800" : status === "approved" ? "bg-green-100 text-green-800"
    : status === "rejected" ? "bg-red-100 text-red-800" : "bg-slate-100 text-slate-600";
  return <span className={`inline-flex max-w-full items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold ${wrap ? "whitespace-normal" : "whitespace-nowrap"} ${color}`}>
    <span aria-hidden="true" className="h-1.5 w-1.5 shrink-0 rounded-full bg-current" />{label ?? requestStatusLabel(status)}
  </span>;
}

function ClassInformation({ detail }: { detail: Detail }) {
  const item = detail.requested_class;
  if (!item) return <section className="rounded-xl border border-pororo-border bg-pororo-content p-4">
    <h3 className="font-bold">{detail.requested_course_name}</h3><p className="mt-2">Chưa được xếp lớp</p>
    <p className="mt-2">Lịch mong muốn: {detail.study_pattern ? patternLabels[detail.study_pattern] : "Chưa có dữ liệu"}</p>
    <p>Ca mong muốn: {detail.shift_code ? shiftLabels[detail.shift_code] : "Chưa có dữ liệu"}</p>
    <p className="mt-3 text-pororo-ink/75">{detail.status === "pending" ? "Yêu cầu khóa học đang chờ xếp lớp." : detail.status === "cancelled" ? "Yêu cầu đã được hủy theo thỏa thuận." : "Yêu cầu chưa được ghi danh."}</p>
  </section>;
  const current = Number.isFinite(item.active_students) && item.active_students >= 0 ? item.active_students : null;
  const maximum = Number.isFinite(item.max_students) && item.max_students > 0 ? item.max_students : null;
  const minimum = Number.isFinite(item.min_students) && item.min_students >= 0 ? item.min_students : null;
  const hasRatio = current !== null && maximum !== null;
  const percent = hasRatio ? Math.min(100, Math.max(0, current / maximum * 100)) : 0;
  const fill = !hasRatio || minimum === null ? "bg-pororo-ink/30" : current < minimum ? "bg-pororo-accent" : "bg-pororo-active";
  return <section className="rounded-xl border border-pororo-border bg-pororo-content p-4">
    <h3 className="font-bold">Lớp đăng ký: {item.name}</h3><p className="mt-1 break-words text-pororo-ink/75">{item.course_name}</p>
    <dl className="mt-4 grid gap-3 sm:grid-cols-2">
      <div><dt className="text-xs text-pororo-ink/75">Trạng thái lớp</dt><dd className="mt-1 font-semibold">{classLabels[item.status] ?? item.status}</dd></div>
      <div><dt className="text-xs text-pororo-ink/75">Giáo viên phụ trách</dt><dd className="mt-1 break-words font-semibold">{detail.teacher_name || "Chưa phân công"}</dd></div>
      <div><dt className="text-xs text-pororo-ink/75">Lịch học</dt><dd className="mt-1">{patternLabels[item.study_pattern] ?? "Chưa cập nhật"}</dd></div>
      <div><dt className="text-xs text-pororo-ink/75">Ca học</dt><dd className="mt-1 tabular-nums">{shiftLabels[item.shift_code] ?? "Chưa cập nhật"}</dd></div>
      <div><dt className="text-xs text-pororo-ink/75">Sĩ số hiện tại / tối đa</dt><dd className="mt-1">
        <p className="font-semibold tabular-nums">{current ?? "—"}/{maximum ?? "—"}</p>
        <div role="progressbar" aria-label={`Độ đầy lớp ${item.name}`} aria-valuemin={0} aria-valuemax={100} aria-valuenow={hasRatio ? percent : undefined}
          aria-valuetext={hasRatio ? `${current}/${maximum} học viên` : "Chưa đủ dữ liệu sĩ số"} className="my-1 h-1.5 w-16 overflow-hidden rounded-full bg-pororo-border/50">
          <div className={`h-full rounded-full ${fill}`} style={{ width: `${percent}%` }} />
        </div><p className="text-xs text-pororo-ink/75">Tối thiểu {minimum ?? "—"} học viên</p>
      </dd></div>
      <div><dt className="text-xs text-pororo-ink/75">Chỗ còn trống</dt><dd className="mt-1 font-semibold tabular-nums">{hasRatio ? `${Math.max(0, maximum - current)} chỗ` : "Chưa có dữ liệu"}</dd></div>
    </dl>
    <p className="mt-4 text-xs text-pororo-ink/75">Thông tin lớp và sĩ số là dữ liệu hiện tại, không phải dữ liệu tại thời điểm xử lý yêu cầu.</p>
  </section>;
}

export function RegistrationRequestDialog({ token, request, initialMode, onClose, onReload, onSuccess }: {
  token: string; request: RegistrationRequest; initialMode: Exclude<Mode, "reject">;
  onClose: () => void; onReload: () => void; onSuccess: (message: string) => void;
}) {
  const [mode, setMode] = useState<Mode>(initialMode);
  const [returnMode, setReturnMode] = useState<Mode>(initialMode);
  const [detail, setDetail] = useState<Detail | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [revision, setRevision] = useState(0);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [note, setNote] = useState("");
  const submitting = useRef(false);
  const mounted = useRef(false);
  const noteRef = useRef<HTMLTextAreaElement>(null);
  const formId = useId();
  const noteId = useId();

  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; };
  }, []);
  useEffect(() => {
    const controller = new AbortController();
    apiRequest<Detail>(token, `/staff/registration-requests/${request.id}`, { signal: controller.signal }).then((data) => {
      if (!controller.signal.aborted) { setDetail(data); setLoadError(""); }
    }).catch((failure) => { if (!controller.signal.aborted) setLoadError(registrationError(failure)); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [token, request.id, revision]);
  useEffect(() => {
    if (mode === "reject" && !loading) noteRef.current?.focus();
  }, [mode, loading]);
  useEffect(() => {
    if (!note.trim()) return;
    function warn(event: BeforeUnloadEvent) { event.preventDefault(); }
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [note]);

  function reloadDetail() { setLoading(true); setLoadError(""); setRevision((value) => value + 1); }
  function close() {
    if (submitting.current) return;
    if (note.trim() && !window.confirm("Bỏ lý do từ chối đang nhập và đóng yêu cầu?")) return;
    onClose();
  }
  function reject() { setReturnMode(mode); setMode("reject"); setError(""); }
  const item = detail ?? request;
  const pending = detail?.status === "pending" && !detail.course_id && Boolean(detail.requested_class_id);
  const legacy = ["awaiting_student_confirmation", "student_confirmed"].includes(item.status);
  const actionable = !loading && !loadError && (pending || legacy) && Boolean(detail?.requested_class_id) && !detail?.course_id;
  const noteLength = Array.from(note.trim()).length;
  const noteError = noteLength > 500 ? "Lý do từ chối tối đa 500 ký tự." : "";
  const rejectionNote = item.status === "rejected" ? item.history.find((event) => event.to_status === "rejected")?.note : null;

  async function decide(action: "approve" | "reject") {
    if (submitting.current || !detail || !actionable || (action === "approve" && !pending) || (action === "reject" && noteError)) return;
    submitting.current = true; setSaving(true); setError("");
    try {
      await apiRequest(token, `/staff/registration-requests/${detail.id}/${action}`, {
        method: "POST", ...(action === "reject" ? { body: JSON.stringify({ note: note.trim() || null }) } : {}),
      });
      if (mounted.current) onSuccess(action === "approve" ? "Phê duyệt ghi danh thành công" : "Từ chối yêu cầu đăng ký thành công");
    } catch (failure) {
      if (!mounted.current) return;
      setError(registrationError(failure));
      if (failure instanceof ApiError && (failure.status === 409 || failure.status === 404)) { onReload(); reloadDetail(); }
    } finally { submitting.current = false; if (mounted.current) setSaving(false); }
  }

  const title = item.course_id ? "Chi tiết đăng ký khóa học" : mode === "history" ? "Lịch sử yêu cầu đăng ký" : mode === "reject" ? "Từ chối yêu cầu đăng ký"
    : mode === "review" && (loading || pending) ? "Xét duyệt yêu cầu đăng ký lớp" : "Chi tiết yêu cầu đăng ký lớp";
  const history = [...item.history].sort((a, b) => Date.parse(a.created_at) - Date.parse(b.created_at) || a.id.localeCompare(b.id));

  return <Modal title={title} busy={saving} onClose={close} footer={<div className="flex w-full flex-wrap items-center justify-end gap-3">{mode === "reject" ? <>
    <Button variant="secondary" disabled={saving} onClick={() => { setMode(returnMode); setError(""); }}>Quay lại</Button>
    <Button variant="danger" type="submit" form={formId} disabled={saving || !actionable || Boolean(noteError)}>{saving ? "Đang từ chối…" : "Xác nhận từ chối"}</Button>
  </> : <>
    <Button variant="secondary" disabled={saving} onClick={close}>Đóng</Button>
    {mode !== "history" && actionable && <Button variant="secondary" className="border-red-200! text-red-700! hover:bg-red-50" disabled={saving} onClick={reject}>Từ chối</Button>}
    {mode === "review" && pending && !loadError && <Button disabled={saving || loading} onClick={() => decide("approve")}>{saving ? "Đang phê duyệt…" : "Phê duyệt ghi danh"}</Button>}
  </>}</div>}>
    <div className="space-y-5 text-sm">
      <div className="flex items-center gap-3"><AccountAvatar name={item.student_name} large /><div className="min-w-0"><p className="break-words font-bold">{item.student_name}</p><p className="mt-1 break-all text-xs text-pororo-ink/75">{item.student_email}</p><p className="mt-1 text-xs text-pororo-ink/75">Ngày gửi: {dateLabel(item.created_at)}</p></div></div>
      <div className="max-w-full overflow-x-auto"><RequestStatusBadge status={item.status} label={item.course_id && item.status === "pending" ? "Chờ xếp lớp" : undefined} /></div>
      {loading ? <p role="status">Đang tải thông tin yêu cầu…</p> : loadError ? <div role="alert" className={errorClass}><p>{loadError}</p><Button variant="secondary" className="mt-2" onClick={reloadDetail}>Thử tải lại</Button></div> : detail && <>
        {legacy && <p className="rounded-lg bg-amber-50 p-3 text-amber-800">Luồng lớp thay thế đang tạm ngừng. Yêu cầu cũ chỉ được tra cứu hoặc từ chối, không được phê duyệt.</p>}
        {mode === "history" ? <>
          <p>Đăng ký: <strong>{detail.requested_class_name ?? detail.requested_course_name}</strong></p>
          {detail.proposed_class_name && <p>Lớp từng được đề xuất: <strong>{detail.proposed_class_name}</strong></p>}
          {!history.length ? <p>Chưa có lịch sử xử lý.</p> : <ol className="space-y-5 border-l border-pororo-border pl-5">
            {history.map((event) => <li key={event.id} className="relative space-y-1"><span aria-hidden="true" className="absolute -left-[25px] top-1.5 h-2 w-2 rounded-full bg-pororo-active" /><p className="font-semibold">{eventLabels[event.action] ?? event.action}</p><p className="text-xs text-pororo-ink/75">{timeLabel(event.created_at)}</p><p className="break-words">Người thực hiện: {event.actor_name}</p><p className="text-xs text-pororo-ink/75">{statusLabels[event.to_status] ?? event.to_status}</p>{event.old_study_pattern && event.new_study_pattern && event.old_shift_code && event.new_shift_code && <p>Trước: {patternLabels[event.old_study_pattern]} · {shiftLabels[event.old_shift_code]}<br />Sau: {patternLabels[event.new_study_pattern]} · {shiftLabels[event.new_shift_code]}</p>}{event.note && <p className="whitespace-pre-wrap break-words">Lý do: {event.note}</p>}</li>)}
          </ol>}
        </> : mode === "reject" ? <form id={formId} className="space-y-4" onSubmit={(event) => { event.preventDefault(); void decide("reject"); }}>
          <p>Lớp đăng ký: <strong>{detail.requested_class_name}</strong></p>
          <FormField id={noteId} label="Lý do từ chối" error={noteError}>
            <Textarea ref={noteRef} id={noteId} name="note" value={note} autoComplete="off" placeholder="Nhập lý do từ chối yêu cầu đăng ký…" disabled={saving} aria-invalid={Boolean(noteError)} aria-describedby={noteError ? `${noteId}-error` : `${noteId}-hint`} onChange={(event) => setNote(event.target.value)} />
            <p id={`${noteId}-hint`} className="mt-1 text-xs text-pororo-ink/75">Không bắt buộc · {noteLength}/500 ký tự.</p>
          </FormField>
          <p className="text-pororo-ink/75">Học viên có thể xem lý do từ chối và tự lựa chọn lớp học khác.</p>
          {!actionable && <p role="alert" className={errorClass}>Yêu cầu không còn mở để từ chối. Vui lòng quay lại xem trạng thái mới.</p>}
        </form> : <>
          <ClassInformation detail={detail} />
          {detail.proposed_class_name && <p>Lớp từng được đề xuất (lịch sử): <strong>{detail.proposed_class_name}</strong></p>}
          {(detail.reviewed_at || detail.reviewer_name) && <p className="text-pororo-ink/75">Người xử lý: {detail.reviewer_name ?? "Chưa có dữ liệu"}{detail.reviewed_at ? ` · ${timeLabel(detail.reviewed_at)}` : ""}</p>}
          {rejectionNote && <p className="whitespace-pre-wrap break-words">Lý do từ chối: {rejectionNote}</p>}
          {detail.enrollment ? <p>Lớp ghi danh thực tế: <strong>{detail.enrollment.class_name}</strong> · {detail.enrollment.status === "active" ? "Đang ghi danh" : "Ghi danh đã hủy"}</p>
            : detail.status === "approved" ? <p className="text-amber-800">Không tìm thấy bản ghi ghi danh tương ứng để xác định lớp thực tế.</p> : null}
          {mode === "review" && pending && <p className="text-pororo-ink/75">Sau khi phê duyệt thành công, học viên sẽ được ghi danh chính thức vào lớp {detail.requested_class_name}.</p>}
        </>}
      </>}
      {error && <p role="alert" className={errorClass}>{error}</p>}
    </div>
  </Modal>;
}
