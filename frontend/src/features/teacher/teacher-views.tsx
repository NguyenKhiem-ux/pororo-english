"use client";

import { useEffect, useRef, useState } from "react";
import { apiRequest, loadApiOptions } from "@/lib/api/admin-api";
import type { TeacherView } from "@/features/portal/portal-menu";
import { errorMessage, inputClass, outcomeLabels, panelClass, type Session } from "@/components/shared/portal-shared";
import TeacherAttendance, { type AttendanceLeaveGuard } from "./teacher-attendance";
import TeacherSchedule from "./teacher-schedule";
import TeacherClasses, { type TeacherClass } from "./teacher-classes";
import TeacherStudentProgress from "./teacher-student-progress";
import { Button } from "@/components/ui/button";
import { DataTable } from "@/components/ui/data-table";
import { Input, Select, Textarea } from "@/components/ui/form-controls";
import { FormField } from "@/components/ui/form-field";
import { tableStyles } from "@/components/ui/styles";
import type { TeacherResult as Result, TeacherRosterFlags } from "@/features/learning-results/result-types";
import { resultError, teachingIssueLabels, DropoutBadge } from "@/features/learning-results/result-ui";

type ResultStudent = { is_dropped_out: boolean; student_id: string; student_name: string; student_email: string; enrollment_status: string; passing_score: number | string | null; outcome_status: string; result: Result | null };
const gradeColumns = [
  { key: "student", label: "Học viên", className: "w-[25%] min-w-56" },
  { key: "midterm", label: "Giữa kỳ", className: "w-24 text-center whitespace-nowrap" },
  { key: "final", label: "Cuối kỳ", className: "w-24 text-center whitespace-nowrap" },
  { key: "comment", label: "Nhận xét", className: "w-[35%] min-w-64" },
  { key: "status", label: "Trạng thái", className: "w-32 whitespace-nowrap" },
  { key: "actions", label: "Thao tác", className: "w-28 text-center whitespace-nowrap" },
];
const gradeCell = "px-3 py-3 align-middle";
const gradeInputFocus = "focus:border-pororo-active!";

function GradeRow({ token, classId, student, flags, onSaved }: {
  token: string; classId: string; student: ResultStudent; flags: Partial<TeacherRosterFlags> | null; onSaved: (result: Result) => void;
}) {
  const [midterm, setMidterm] = useState(student.result?.midterm_score?.toString() ?? "");
  const [final, setFinal] = useState(student.result?.final_score?.toString() ?? "");
  const [comment, setComment] = useState(student.result?.comment ?? "");
  const [reason, setReason] = useState(student.result?.missing_final_reason ?? "");
  const [baseline, setBaseline] = useState(() => ({ midterm_score: score(student.result?.midterm_score), final_score: score(student.result?.final_score), comment: student.result?.comment?.trim() || null, missing_final_reason: student.result?.missing_final_reason ?? null }));
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(false);
  const [badInput, setBadInput] = useState({ midterm: false, final: false });
  const [error, setError] = useState("");
  const saving = useRef(false);
  const active = useRef(true);
  const midtermInput = useRef<HTMLInputElement>(null);
  const finalInput = useRef<HTMLInputElement>(null);
  function score(value: string | number | null | undefined) { return value === null || value === undefined || String(value).trim() === "" ? null : Number(value); }
  const current = { midterm_score: score(midterm), final_score: score(final), comment: comment.trim() || null };
  const canEdit = student.enrollment_status === "active" && flags?.can_edit_results !== false && flags?.class_status !== "completed";
  const canEnterFinal = canEdit && flags?.can_enter_final_score !== false;
  const reasonChanged = current.final_score === null && (reason.trim() || null) !== baseline.missing_final_reason;
  const changed = current.midterm_score !== baseline.midterm_score || current.final_score !== baseline.final_score || current.comment !== baseline.comment || reasonChanged;
  const validScore = (value: number | null) => value === null || (Number.isFinite(value) && value >= 0 && value <= 10);
  const midtermInvalid = badInput.midterm || !validScore(current.midterm_score);
  const finalInvalid = badInput.final || !validScore(current.final_score);
  const finalRestricted = !canEnterFinal && current.final_score !== baseline.final_score;
  const validationError = badInput.midterm || badInput.final ? "Vui lòng nhập điểm là số hợp lệ trong thang 0–10."
    : midtermInvalid || finalInvalid ? "Điểm phải thuộc thang 0–10."
      : finalRestricted ? "Chỉ được nhập điểm cuối kỳ sau khi hoàn thành toàn bộ số buổi giảng dạy."
      : current.final_score === null && reason.length > 0 && !reason.trim() ? "Lý do thiếu điểm không thể chỉ chứa khoảng trắng." : "";
  const rowError = error || validationError;
  const errorId = `gradebook-${student.student_id}-error`;
  useEffect(() => { active.current = true; return () => { active.current = false; }; }, []);
  function edited() {
    setSaved(false); setError("");
    setBadInput({ midterm: Boolean(midtermInput.current?.validity.badInput), final: Boolean(finalInput.current?.validity.badInput) });
  }
  async function save() {
    if (!canEdit || !changed || saving.current) return;
    const invalidInput = [midtermInput.current, finalInput.current].find((input) => input?.validity.badInput);
    if (invalidInput) { setError("Vui lòng nhập điểm là số hợp lệ trong thang 0–10."); invalidInput.focus(); return; }
    const patch: { midterm_score?: number | null; final_score?: number | null; comment?: string | null; missing_final_reason?: string | null } = {};
    if (current.midterm_score !== baseline.midterm_score) patch.midterm_score = current.midterm_score;
    if (current.final_score !== baseline.final_score) patch.final_score = current.final_score;
    if (current.comment !== baseline.comment) patch.comment = current.comment;
    if (reasonChanged) patch.missing_final_reason = reason.trim() || null;
    if ([patch.midterm_score, patch.final_score].some((value) => value !== undefined && value !== null && (!Number.isFinite(value) || value < 0 || value > 10))) { setError("Điểm phải thuộc thang 0–10."); return; }
    if ("final_score" in patch && !canEnterFinal) { setError("Chỉ được nhập điểm cuối kỳ sau khi hoàn thành toàn bộ số buổi giảng dạy."); return; }
    saving.current = true; setBusy(true); setSaved(false); setError("");
    try {
      const result = await apiRequest<Result>(token, `/classes/${classId}/learning-results/${student.student_id}`, { method: "PATCH", body: JSON.stringify(patch) });
      if (!active.current) return;
      setBaseline({ midterm_score: score(result.midterm_score), final_score: score(result.final_score), comment: result.comment?.trim() || null, missing_final_reason: result.missing_final_reason });
      setReason(result.missing_final_reason ?? "");
      setMidterm(result.midterm_score?.toString() ?? ""); setFinal(result.final_score?.toString() ?? ""); setComment(result.comment ?? "");
      onSaved(result);
      setSaved(true);
    } catch (failure) { if (active.current) setError(resultError(failure)); }
    finally { saving.current = false; if (active.current) setBusy(false); }
  }
  return <><tr className={`${tableStyles.row} focus-within:bg-pororo-hover/60!`}>
    <td className={`${gradeCell} min-w-56`}><p className="break-words font-bold">{student.student_name}</p><p className="mt-1 break-all text-xs text-pororo-ink/75">{student.student_email}</p><DropoutBadge droppedOut={student.is_dropped_out} /></td>
    <td className={`${gradeCell} text-center`}><Input ref={midtermInput} aria-label={`Điểm giữa kỳ ${student.student_name}`} name={`midterm-${student.student_id}`} type="number" min="0" max="10" step="0.1" disabled={busy || !canEdit} aria-invalid={midtermInvalid} aria-describedby={rowError ? errorId : undefined} className={`w-20! text-center tabular-nums ${gradeInputFocus}`} value={midterm} onChange={(event) => { setMidterm(event.target.value); edited(); }} /></td>
    <td className={`${gradeCell} text-center`}><Input ref={finalInput} aria-label={`Điểm cuối kỳ ${student.student_name}`} name={`final-${student.student_id}`} type="number" min="0" max="10" step="0.1" disabled={busy || !canEnterFinal} aria-invalid={finalInvalid} aria-describedby={rowError ? errorId : undefined} className={`w-20! text-center tabular-nums ${gradeInputFocus}`} value={final} onChange={(event) => { setFinal(event.target.value); edited(); }} /></td>
    <td className={`${gradeCell} min-w-64`}>
      <Textarea aria-label={`Nhận xét ${student.student_name}`} name={`comment-${student.student_id}`} maxLength={1000} rows={2} disabled={busy || !canEdit} aria-describedby={rowError ? errorId : undefined} className={gradeInputFocus} value={comment} onChange={(event) => { setComment(event.target.value); edited(); }} />
      {current.final_score === null && (canEdit || baseline.missing_final_reason) && <details className="mt-2 text-sm">
        <summary className="cursor-pointer font-semibold">Lý do thiếu điểm cuối kỳ{baseline.missing_final_reason ? " · Đã giải trình" : ""}</summary>
        <p className="my-2 text-xs text-pororo-ink/75">Nếu học viên vẫn thiếu điểm khi kết thúc lớp, giáo viên cần ghi lý do tại đây.</p>
        {student.is_dropped_out && canEdit && <Button variant="secondary" className="mb-2 text-xs" disabled={busy} onClick={() => { setReason("Học viên bỏ học"); edited(); }}>Dùng lý do Học viên bỏ học</Button>}
        <Textarea aria-label={`Lý do thiếu điểm cuối kỳ ${student.student_name}`} maxLength={1000} rows={2} disabled={busy || !canEdit} value={reason} aria-describedby={rowError ? errorId : undefined} onChange={(event) => { setReason(event.target.value); edited(); }} />
      </details>}
    </td>
    <td className={gradeCell}><span className="inline-flex whitespace-nowrap rounded-lg bg-pororo-header px-3 py-1.5 text-sm">{outcomeLabels[student.outcome_status] ?? student.outcome_status}</span></td>
    <td className={`${gradeCell} text-center`} aria-live="polite" aria-atomic="true">
      {saved && !changed && !busy ? <span className="inline-flex min-w-20 items-center justify-center gap-1.5 whitespace-nowrap font-semibold text-green-700"><svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="h-5 w-5"><path d="m5 12 4 4L19 6" /></svg>Đã lưu</span>
        : <Button disabled={busy || !canEdit || !changed || Boolean(validationError)} onClick={save} className="min-w-20 whitespace-nowrap disabled:cursor-not-allowed! disabled:bg-slate-200 disabled:text-slate-500 disabled:opacity-100!">{busy ? "Đang lưu…" : "Lưu"}</Button>}
    </td>
  </tr>
    {rowError && <tr><td colSpan={6} className="px-3 pb-3"><p id={errorId} role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-800">{student.student_name}: {rowError}</p></td></tr>}
  </>;
}

export function TeacherScreen({ token, view, initialClassId = "", initialSessionId = "", onNavigate, onLeaveGuardChange, onAttendanceSelectionChange }: {
  token: string; view: TeacherView; initialClassId?: string; initialSessionId?: string;
  onNavigate: (view: TeacherView, classId: string, sessionId?: string) => void;
  onLeaveGuardChange: (guard: AttendanceLeaveGuard | null) => void;
  onAttendanceSelectionChange: (classId: string, sessionId: string) => void;
}) {
  const [sessions, setSessions] = useState<Session[]>([]);
  const [loading, setLoading] = useState(true);
  const [sessionsRevision, setSessionsRevision] = useState(0);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [classId, setClassId] = useState(initialClassId);
  const [results, setResults] = useState<ResultStudent[]>([]);
  const [detailLoading, setDetailLoading] = useState(false);
  const [gradeFlags, setGradeFlags] = useState<Partial<TeacherRosterFlags> | null>(null);
  const [linkRevision, setLinkRevision] = useState(0);
  const [linked, setLinked] = useState<{ key: string; item: TeacherClass | null; error: string }>({ key: "", item: null, error: "" });
  const needsLinkedClass = Boolean(initialClassId) && (view === "teaching-schedule" || view === "gradebook");
  const linkKey = `${token}|${initialClassId}|${linkRevision}`;

  useEffect(() => {
    if (!needsLinkedClass) return;
    const controller = new AbortController();
    apiRequest<TeacherClass>(token, `/teacher/classes/${encodeURIComponent(initialClassId)}`, { signal: controller.signal })
      .then((item) => { if (!controller.signal.aborted) setLinked({ key: linkKey, item, error: "" }); })
      .catch((cause: unknown) => { if (!controller.signal.aborted) setLinked({ key: linkKey, item: null, error: errorMessage(cause) }); });
    return () => controller.abort();
  }, [token, initialClassId, needsLinkedClass, linkKey]);

  useEffect(() => {
    if (view === "teaching-schedule" || view === "assigned-classes" || view === "student-progress") return;
    const controller = new AbortController();
    loadApiOptions<Session>(token, "/class-sessions", controller.signal)
      .then((items) => { if (!controller.signal.aborted) { setSessions(items); setDetailLoading(items.length > 0); setError(""); } })
      .catch((error: unknown) => { if (!controller.signal.aborted) setError(errorMessage(error)); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [token, view, sessionsRevision]);

  const classOptions = new Map(sessions.map((item) => [item.class_id, { id: item.class_id, name: item.class_name }]));
  if (needsLinkedClass && linked.key === linkKey && linked.item) classOptions.set(linked.item.id, { id: linked.item.id, name: linked.item.name });
  const classes = Array.from(classOptions.values());
  const selectedClass = classId || classes[0]?.id || "";

  useEffect(() => {
    if (view !== "gradebook" && view !== "learning-results") return;
    if (needsLinkedClass && (linked.key !== linkKey || linked.error || !linked.item)) return;
    const target = selectedClass;
    if (!target) return;
    const controller = new AbortController();
    apiRequest<{ items: ResultStudent[] } & Partial<TeacherRosterFlags>>(token, `/classes/${target}/learning-results`, { signal: controller.signal })
      .then(({ items, class_status, can_edit_results, can_enter_final_score, final_score_entry_issues }) => {
        if (controller.signal.aborted) return;
        setResults(items);
        setGradeFlags({ class_status, can_edit_results, can_enter_final_score, final_score_entry_issues });
        setError("");
      })
      .catch((error: unknown) => { if (!controller.signal.aborted) setError(errorMessage(error)); })
      .finally(() => { if (!controller.signal.aborted) setDetailLoading(false); });
    return () => controller.abort();
  }, [token, view, selectedClass, needsLinkedClass, linked, linkKey]);

  if (needsLinkedClass && linked.key !== linkKey) return <section className={panelClass}><p role="status">Đang xác minh lớp được chọn…</p></section>;
  if (needsLinkedClass && linked.error) return <section className={panelClass}><p role="alert">{linked.error}</p><Button variant="secondary" onClick={() => setLinkRevision((value) => value + 1)}>Thử lại</Button></section>;
  if (view === "attendance") return <TeacherAttendance token={token} sessions={sessions} loadingSessions={loading} sessionsError={error} initialClassId={initialClassId} initialSessionId={initialSessionId} onLeaveGuardChange={onLeaveGuardChange} onSelectionChange={onAttendanceSelectionChange} onReloadSessions={() => { setLoading(true); setSessionsRevision((value) => value + 1); }} onConfirmed={(updated) => setSessions((current) => current.map((item) => item.id === updated.id ? updated : item))} />;
  if (view === "teaching-schedule") return <TeacherSchedule token={token} initialClass={needsLinkedClass && linked.item ? linked.item : undefined} onAttend={(classId, sessionId) => onNavigate("attendance", classId, sessionId)} />;
  if (view === "assigned-classes") return <TeacherClasses token={token} onNavigate={onNavigate} />;
  if (view === "student-progress") return <TeacherStudentProgress token={token} />;

  if (view === "gradebook") {
    const passingScore = !loading && !detailLoading && !error ? results[0]?.passing_score ?? "—" : "—";
    return <section className="space-y-5 text-pororo-ink" aria-busy={loading || detailLoading}>
      <div className="space-y-5 rounded-2xl border border-pororo-border bg-pororo-card p-4 sm:p-5">
        <div className="grid gap-5 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] sm:gap-8 lg:max-w-3xl">
          <FormField id="teacher-gradebook-class" label="Chọn lớp"><Select id="teacher-gradebook-class" name="gradebook-class" value={selectedClass} onChange={(event) => { setClassId(event.target.value); setDetailLoading(true); setMessage(""); }}>
            <option value="" disabled>Chọn lớp</option>{classes.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
          </Select></FormField>
          <div className="space-y-2 border-t border-pororo-border pt-4 sm:border-t-0 sm:border-l sm:pt-0 sm:pl-8"><p className="text-sm font-semibold">Điểm chuẩn của lớp</p><p className="text-2xl font-semibold tabular-nums" aria-live="polite">{passingScore}</p></div>
        </div>
        {loading || detailLoading ? <p role="status" className="text-sm text-pororo-ink/75">Đang tải dữ liệu…</p> : null}
        {error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-800">{error}</p>}
        {!loading && !detailLoading && !error && <>
          {gradeFlags?.can_edit_results === false ? <p className="text-sm text-pororo-ink/75">Lớp đã kết thúc hoặc không cho phép cập nhật kết quả. Điểm và nhận xét chỉ được xem.</p> : gradeFlags?.can_enter_final_score === false ? <div className="rounded-lg bg-pororo-header p-3 text-sm"><p>Chỉ được nhập điểm cuối kỳ sau khi hoàn thành toàn bộ số buổi giảng dạy. Điểm giữa kỳ và nhận xét vẫn có thể lưu riêng.</p>{gradeFlags.final_score_entry_issues && gradeFlags.final_score_entry_issues.length > 0 && <ul className="mt-2 list-inside list-disc">{gradeFlags.final_score_entry_issues.map((issue) => <li key={issue}>{teachingIssueLabels[issue] ?? "Điều kiện giảng dạy chưa được xác nhận."}</li>)}</ul>}</div> : gradeFlags?.can_enter_final_score === undefined ? <p className="text-sm text-pororo-ink/75">Chưa có thông tin điều kiện nhập điểm cuối kỳ; hệ thống sẽ kiểm tra khi lưu.</p> : null}
        </>}
      </div>
      <div className="overflow-hidden rounded-2xl border border-pororo-border bg-pororo-card">
        <h2 className="px-4 py-4 text-xl font-extrabold sm:px-5">Bảng nhập điểm</h2>
        <DataTable caption="Bảng nhập điểm và nhận xét học viên của lớp được chọn" columns={gradeColumns}>
          {loading || detailLoading ? <tr><td colSpan={6} className="p-6 text-center text-pororo-ink/75">Đang tải bảng điểm…</td></tr> : error ? <tr><td colSpan={6} className="p-6 text-center text-pororo-ink/75">Chưa tải được bảng điểm.</td></tr> : results.map((student) => <GradeRow key={`${selectedClass}-${student.student_id}`} token={token} classId={selectedClass} student={student} flags={gradeFlags} onSaved={(result) => setResults((current) => current.map((row) => row.student_id === student.student_id ? { ...row, result } : row))} />)}
          {!loading && !detailLoading && !error && results.length === 0 && <tr><td colSpan={6} className="p-6 text-center text-pororo-ink/75">Chưa có học viên trong lớp.</td></tr>}
        </DataTable>
      </div>
    </section>;
  }

  return <section className={panelClass} aria-busy={loading || detailLoading}>
    <h2 className="text-xl font-extrabold text-[#064B60]">Kết quả học tập</h2>
    <label className="block max-w-xl text-sm font-semibold">Lớp<select className={inputClass} value={selectedClass} onChange={(event) => { setClassId(event.target.value); setDetailLoading(true); setMessage(""); }}><option value="">Chọn lớp</option>{classes.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
    {loading || detailLoading ? <p role="status">Đang tải dữ liệu...</p> : null}
    {error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-red-700">{error}</p>}{message && <p role="status" className="rounded-lg bg-[#EAF8FA] p-3">{message}</p>}
    {!loading && !detailLoading && !error && view === "learning-results" && <div className="overflow-x-auto"><table className="w-full min-w-[700px] text-left text-sm"><thead className="bg-[#D9F1F4]"><tr>{["Học viên", "Giữa kỳ", "Cuối kỳ", "Điểm chuẩn", "Kết quả", "Nhận xét"].map((label) => <th key={label} className="p-3">{label}</th>)}</tr></thead><tbody>{results.map((student) => <tr key={student.student_id} className="border-b"><td className="p-3">{student.student_name}</td><td className="p-3">{student.result?.midterm_score ?? "—"}</td><td className="p-3">{student.result?.final_score ?? "—"}</td><td className="p-3">{student.passing_score ?? "—"}</td><td className="p-3">{outcomeLabels[student.outcome_status] ?? student.outcome_status}</td><td className="p-3">{student.result?.comment || "—"}</td></tr>)}{results.length === 0 && <tr><td colSpan={6} className="p-3">Chưa có kết quả học tập.</td></tr>}</tbody></table></div>}
  </section>;
}
