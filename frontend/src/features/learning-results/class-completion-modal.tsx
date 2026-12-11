"use client";

import { useEffect, useId, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Modal } from "@/components/ui/modal";
import { focusRing } from "@/components/ui/styles";
import type { EnglishClass } from "@/features/admin/class-ui";
import { AttendanceLoadError as LoadError, ClassStatusBadge, countLabel } from "@/features/attendance/attendance-ui";
import { adminRequest, ApiError } from "@/lib/api/admin-api";
import type { ClassCompletionCheck } from "./result-types";
import { resultError, teachingIssueLabels } from "./result-ui";

export default function ClassCompletionModal({ token, item, onClose, onConfirm }: {
  token: string; item: EnglishClass; onClose: () => void; onConfirm: (confirmationToken?: string) => Promise<void>;
}) {
  const [data, setData] = useState<ClassCompletionCheck | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [submitError, setSubmitError] = useState("");
  const [acknowledged, setAcknowledged] = useState(false);
  const [busy, setBusy] = useState(false);
  const [revision, setRevision] = useState(0);
  const saving = useRef(false);
  const checkboxId = useId();
  useEffect(() => {
    const controller = new AbortController();
    adminRequest<ClassCompletionCheck>(token, `/classes/${encodeURIComponent(item.id)}/completion-check`, { signal: controller.signal }).then((result) => {
      if (!controller.signal.aborted) { setData(result); setLoadError(""); }
    }).catch((failure) => { if (!controller.signal.aborted) { setData(null); setLoadError(resultError(failure)); } })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [token, item.id, revision]);
  function reload(message = "") {
    setData(null); setLoading(true); setLoadError(""); setAcknowledged(false); setSubmitError(message); setRevision((value) => value + 1);
  }
  const allowed = Boolean(data?.can_complete_class && !loading && !loadError && (!data.requires_missing_final_confirmation || (acknowledged && data.missing_final_scores_token)));
  async function confirm() {
    if (!allowed || !data || saving.current) return;
    saving.current = true; setBusy(true); setSubmitError("");
    try { await onConfirm(data.requires_missing_final_confirmation ? data.missing_final_scores_token ?? undefined : undefined); }
    catch (failure) {
      const message = resultError(failure);
      if (failure instanceof ApiError && failure.status === 409) reload(`${message} Điều kiện được tải lại; vui lòng xem và xác nhận lại.`);
      else setSubmitError(message);
    } finally { saving.current = false; setBusy(false); }
  }
  const summary = data?.class_summary;
  return <Modal title="Xác nhận kết thúc lớp học" size="wide" busy={busy} onClose={onClose} footer={<>
    <Button variant="secondary" disabled={busy} onClick={onClose}>Quay lại</Button><Button disabled={busy || !allowed} onClick={confirm}>{busy ? "Đang xử lý…" : "Xác nhận kết thúc"}</Button>
  </>}>
    <div className="space-y-5 text-sm" aria-busy={loading}>
      <div className="flex flex-wrap items-start justify-between gap-3"><div><p className="text-xl font-bold">Lớp {summary?.class_name ?? item.name}</p><p className="mt-1 break-words text-pororo-ink/75">{summary?.course_name ?? item.course_name}</p></div><ClassStatusBadge status={summary?.class_status ?? item.status} /></div>
      {loading && <p role="status">Đang kiểm tra điều kiện kết thúc lớp…</p>}
      {loadError && <LoadError message={loadError} onRetry={() => reload()} />}
      {data && summary && <>
        <dl className="divide-y divide-pororo-border rounded-xl border border-pororo-border bg-pororo-content px-4">
          {[
            ["Tiến độ giảng dạy", `${countLabel(summary.teaching.confirmed_sessions)}/${countLabel(summary.teaching.required_sessions)} buổi`],
            ["Học viên cần đánh giá", countLabel(summary.evaluation_students)],
            ["Đã có điểm cuối kỳ", countLabel(summary.final_progress.completed)],
            ["Chưa có điểm cuối kỳ", countLabel(summary.missing_final_scores)],
          ].map(([label, value]) => <div key={label} className="flex items-center justify-between gap-4 py-3"><dt className="text-pororo-ink/75">{label}</dt><dd className="shrink-0 font-bold tabular-nums">{value}</dd></div>)}
        </dl>
        {!data.can_complete_class && <div role="alert" className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-amber-800"><p className="font-semibold">Lớp chưa đủ điều kiện kết thúc.</p><ul className="mt-2 list-inside list-disc space-y-1">
          {summary.class_status !== "ongoing" && <li>Chỉ lớp đang học mới được kết thúc.</li>}
          {summary.teaching.issues.map((issue) => <li key={issue}>{teachingIssueLabels[issue]}</li>)}
          {!summary.evaluation_scope_known && <li>Chưa xác định được phạm vi học viên cần đánh giá từ lịch sử ghi danh.</li>}
          {data.unexplained_missing_final_count > 0 && <li>Yêu cầu giáo viên phụ trách bổ sung lý do cho {data.unexplained_missing_final_count} học viên chưa giải trình, sau đó tải lại điều kiện.</li>}
        </ul></div>}
        {data.requires_missing_final_confirmation && <>
          <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 leading-relaxed text-amber-800"><p className="font-bold">Còn {countLabel(summary.missing_final_scores)} học viên chưa có điểm cuối kỳ</p><p className="mt-2">Vui lòng xác minh với giáo viên rằng những học viên này không còn chờ thi bù. Sau khi kết thúc lớp, điểm và nhận xét sẽ không thể chỉnh sửa.</p></div>
          <section aria-labelledby={`${checkboxId}-students`}><h3 id={`${checkboxId}-students`} className="mb-3 font-bold">Danh sách học viên chưa có điểm</h3><ol tabIndex={0} aria-label="Danh sách đầy đủ học viên thiếu điểm cuối kỳ" className={`max-h-56 divide-y divide-pororo-border overflow-y-auto overscroll-contain rounded-xl border border-pororo-border ${focusRing}`}>
            {data.missing_final_students.map((student, index) => <li key={student.student_id} className="p-3">
              <div className="flex flex-wrap items-center justify-between gap-2"><p className="break-words font-semibold">{index + 1}. {student.student_name}</p>
                <span className={`rounded-full px-3 py-1 text-xs font-semibold ${student.missing_final_reason ? "bg-pororo-header text-pororo-ink" : "bg-amber-100 text-amber-800"}`}>{student.missing_final_reason ? "Đã giải trình" : "Chưa giải trình"}</span>
              </div>
              <p className="mt-1 break-all text-xs text-pororo-ink/70">{student.student_email}</p>
              {student.missing_final_reason && <p className="mt-2 whitespace-pre-wrap break-words">{student.missing_final_reason}</p>}
            </li>)}
          </ol></section>
          <label htmlFor={checkboxId} className="flex cursor-pointer items-start gap-3 leading-relaxed"><input id={checkboxId} name="confirm-missing-final-scores" type="checkbox" checked={acknowledged} disabled={busy || !data.can_complete_class} onChange={(event) => setAcknowledged(event.target.checked)} className={`mt-0.5 h-5 w-5 shrink-0 accent-pororo-active ${focusRing}`} /><span>Tôi đã xác minh và đồng ý kết thúc lớp khi còn học viên chưa có điểm cuối kỳ.</span></label>
        </>}
        <p className="text-xs leading-relaxed text-pororo-ink/75">Sau khi kết thúc lớp, điểm và nhận xét được khóa. Học viên thiếu điểm cuối kỳ có kết quả Chưa đánh giá; hệ thống không tự gán điểm 0.</p>
        <Button variant="secondary" disabled={busy} onClick={() => reload()}>Tải lại điều kiện</Button>
      </>}
      {submitError && <p role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-red-800">{submitError}</p>}
    </div>
  </Modal>;
}
