"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { DataTable, type DataTableColumn } from "@/components/ui/data-table";
import { Input, Select } from "@/components/ui/form-controls";
import { Pagination } from "@/components/ui/pagination";
import { focusRing, tableStyles } from "@/components/ui/styles";
import { AccountAvatar } from "@/features/admin/account-ui";
import { AttendanceLoadError as LoadError, ClassStatusBadge, TeacherIdentity, countLabel } from "@/features/attendance/attendance-ui";
import { adminRequest } from "@/lib/api/admin-api";
import type { ClassResultStudents, OutcomeStatus, StudentResultSummary } from "./result-types";
import { enrollmentLabels, EvaluationMetric, outcomeLabels, PassRate, ResultBadge, resultError, scoreLabel } from "./result-ui";
import StudentResultModal from "./student-result-modal";

const columns: DataTableColumn[] = [
  { key: "index", label: "STT", className: "w-14 text-center" },
  { key: "student", label: "Học viên", className: "min-w-52" },
  { key: "midterm", label: "Giữa kỳ", className: "whitespace-nowrap text-center" },
  { key: "final", label: "Cuối kỳ", className: "whitespace-nowrap text-center" },
  { key: "outcome", label: "Kết quả", className: "min-w-40" },
  { key: "comment", label: "Nhận xét", className: "min-w-52" },
  { key: "actions", label: "Thao tác", className: "whitespace-nowrap text-center" },
];
const card = "rounded-2xl border border-pororo-border bg-white p-4 sm:p-5";
function SummaryTile({ label, children, note, color = "" }: { label: string; children: ReactNode; note: string; color?: string }) {
  return <div className={card}><dt className="text-sm text-pororo-ink/75">{label}</dt><dd className={`mt-2 text-2xl font-bold tabular-nums ${color}`}>{children}</dd><dd className="mt-2 text-xs text-pororo-ink/75">{note}</dd></div>;
}

export default function ClassResultDetails({ token, classId, onBack }: { token: string; classId: string; onBack: () => void }) {
  const [data, setData] = useState<ClassResultStudents | null>(null);
  const [view, setView] = useState({ q: "", outcome: "" as OutcomeStatus | "", page: 1, limit: 10 });
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);
  const [student, setStudent] = useState<StudentResultSummary | null>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const { q, outcome, page, limit } = view;
  useEffect(() => { heading.current?.focus(); }, []);
  useEffect(() => {
    if (search.trim() !== q) return;
    const controller = new AbortController();
    let redirected = false;
    const params = new URLSearchParams({ q, limit: String(limit), offset: String((page - 1) * limit) });
    if (outcome) params.set("outcome_status", outcome);
    adminRequest<ClassResultStudents>(token, `/learning-result-statistics/classes/${encodeURIComponent(classId)}/students?${params}`, { signal: controller.signal }).then((result) => {
      if (controller.signal.aborted) return;
      const lastPage = Math.max(1, Math.ceil(result.total / limit));
      if (page > lastPage) { redirected = true; setView((current) => ({ ...current, page: lastPage })); return; }
      setData(result); setError("");
    }).catch((failure) => { if (!controller.signal.aborted) { setData(null); setError(resultError(failure)); } })
      .finally(() => { if (!controller.signal.aborted && !redirected) setLoading(false); });
    return () => controller.abort();
  }, [token, classId, search, q, outcome, page, limit, revision]);
  useEffect(() => {
    const value = search.trim();
    if (value === q) return;
    const timer = window.setTimeout(() => { setLoading(true); setError(""); setView((current) => ({ ...current, q: value, page: 1 })); }, 350);
    return () => window.clearTimeout(timer);
  }, [search, q]);
  function changeView(change: Partial<typeof view>) {
    const next = { ...view, ...change, q: search.trim(), ...(q !== search.trim() ? { page: 1 } : {}) };
    if (JSON.stringify(next) === JSON.stringify(view)) return;
    setLoading(true); setError(""); setView(next);
  }
  const summary = data?.class_summary;
  return <section className="space-y-4 text-pororo-ink" aria-busy={loading}>
    <Button variant="secondary" className="inline-flex items-center gap-2" onClick={onBack}><svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" className="h-4 w-4"><path d="M20 12H4m6-6-6 6 6 6" /></svg>Quay lại danh sách lớp</Button>
    <div className={card}>
      <div className="flex flex-wrap items-start justify-between gap-3"><div><h2 ref={heading} tabIndex={-1} className={`text-2xl font-extrabold sm:text-[28px] ${focusRing}`}>Kết quả học tập{summary ? ` — ${summary.class_name}` : ""}</h2>{summary && <p className="mt-2 break-words text-sm text-pororo-ink/75">{summary.course_name}</p>}</div>{summary && <ClassStatusBadge status={summary.class_status} />}</div>
      {summary && <>
        <div className="mt-5 flex flex-wrap items-center gap-x-8 gap-y-4"><TeacherIdentity item={summary} /><div><p className="text-xs text-pororo-ink/75">Điểm chuẩn áp dụng</p><p className="mt-1 font-bold tabular-nums">{scoreLabel(summary.passing_score)} / 10</p><p className="mt-1 text-xs text-pororo-ink/70">{summary.passing_score_source === "completion_snapshot" ? "Tại thời điểm kết thúc lớp" : "Theo khóa học hiện tại"}</p></div>
          <div><p className="mb-1 text-xs text-pororo-ink/75">Tỷ lệ đạt chính thức</p><PassRate item={summary} /></div><p className="text-sm font-semibold tabular-nums">Đã dạy {countLabel(summary.teaching.confirmed_sessions)}/{countLabel(summary.teaching.required_sessions)} buổi</p>
        </div>
        {!summary.evaluation_scope_known && <p className="mt-4 rounded-lg bg-amber-50 p-3 text-sm text-amber-800">Chưa xác định được phạm vi đánh giá từ lịch sử ghi danh. Điểm và nhận xét được giữ nguyên; các thống kê chưa xác định hiển thị dấu gạch ngang.</p>}
        {summary.can_enter_final_score && summary.class_status === "ongoing" && <p className="mt-4 rounded-lg bg-pororo-header p-3 text-sm">Đã hoàn thành giảng dạy — Đang đánh giá cuối kỳ.{summary.missing_final_scores !== null ? ` Còn ${countLabel(summary.missing_final_scores)} học viên chưa có điểm cuối kỳ.` : ""}</p>}
      </>}
    </div>
    {summary && <>
      <dl className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <SummaryTile label="Cần đánh giá" note={`Theo phạm vi đánh giá; hiện có ${countLabel(summary.current_enrollments)} học viên đang ghi danh`}>{countLabel(summary.evaluation_students)}</SummaryTile>
        {summary.class_status === "completed" ? <>
          <SummaryTile label="Đạt yêu cầu" color="text-green-800" note={`Trong ${countLabel(summary.officially_evaluated)} học viên đã đánh giá`}>{countLabel(summary.passed)}</SummaryTile>
          <SummaryTile label="Không đạt" color="text-red-700" note="Kết quả chính thức khi kết thúc lớp">{countLabel(summary.failed)}</SummaryTile>
          <SummaryTile label="Chưa đánh giá" color="text-amber-800" note="Chưa có điểm cuối kỳ hoặc thiếu tiêu chí hợp lệ">{countLabel(summary.not_evaluated)}</SummaryTile>
        </> : <>
          <SummaryTile label="Tiến độ giảng dạy" note="Số buổi đã xác nhận hợp lệ">{countLabel(summary.teaching.confirmed_sessions)}/{countLabel(summary.teaching.required_sessions)}</SummaryTile>
          <SummaryTile label="Đã có điểm giữa kỳ" note="Không tham gia công thức xét đạt cuối khóa">{countLabel(summary.midterm_progress.completed)}/{countLabel(summary.midterm_progress.total)}</SummaryTile>
          <SummaryTile label="Điểm cuối kỳ" note={summary.final_progress.completed !== null && summary.final_progress.completed > 0 ? `Đã ghi nhận ${countLabel(summary.final_progress.completed)}/${countLabel(summary.final_progress.total)}; chưa phải kết quả chính thức` : "Chưa có kết quả chính thức"}>{summary.final_progress.status === "not_due" || summary.final_progress.status === "unknown" ? <span className="text-base">{summary.final_progress.status === "not_due" ? "Chưa đến giai đoạn" : "Chưa xác định"}</span> : `${countLabel(summary.final_progress.completed)}/${countLabel(summary.final_progress.total)}`}</SummaryTile>
        </>}
      </dl>
      <section className={card}><h3 className="mb-4 text-base font-bold">Tiến độ đánh giá của giáo viên</h3><div className="grid gap-5 lg:grid-cols-3"><EvaluationMetric label="Điểm giữa kỳ" progress={summary.midterm_progress} /><EvaluationMetric label="Điểm cuối kỳ" progress={summary.final_progress} /><EvaluationMetric label="Nhận xét học viên" progress={summary.comment_progress} /></div></section>
    </>}
    <div className="overflow-hidden rounded-2xl border border-pororo-border bg-white">
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-pororo-border p-4 sm:p-5"><h3 className="text-base font-bold">Danh sách kết quả học tập</h3><div className="flex w-full flex-col gap-3 lg:w-auto lg:flex-row">
        <Input name="result-student-search" aria-label="Tìm tên học viên, email" autoComplete="off" maxLength={150} className="lg:w-72" placeholder="Tìm tên học viên, email…" value={search} onChange={(event) => setSearch(event.target.value)} />
        <Select name="result-outcome" aria-label="Lọc kết quả học tập" className="lg:w-52" value={outcome} onChange={(event) => changeView({ outcome: event.target.value as typeof outcome, page: 1 })}><option value="">Tất cả kết quả</option>{Object.entries(outcomeLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</Select>
      </div></div>
      <DataTable caption="Điểm và nhận xét của học viên theo lớp" columns={columns}>
        {loading ? <tr><td colSpan={7} role="status" className="p-8 text-center">Đang tải kết quả của lớp…</td></tr>
          : error ? <tr><td colSpan={7} className="p-5"><LoadError message={error} onRetry={() => { setLoading(true); setRevision((value) => value + 1); }} /></td></tr>
          : !data?.items.length ? <tr><td colSpan={7} className="p-8 text-center">{q || outcome ? "Không tìm thấy học viên phù hợp." : "Chưa có học viên trong lịch sử ghi danh của lớp."}</td></tr>
          : data.items.map((item, index) => <tr key={item.student_id} className={`${tableStyles.row} [&>td]:align-middle`}>
            <td className={tableStyles.indexCell}>{(page - 1) * limit + index + 1}</td>
            <td className={tableStyles.cell}><div className="flex items-center gap-2"><AccountAvatar name={item.student_name} /><div className="min-w-0"><p className="break-words font-semibold">{item.student_name}</p><p className={`mt-1 text-xs ${item.enrollment_status === "cancelled" ? "text-amber-800" : "text-pororo-ink/70"}`}>{item.enrollment_status ? enrollmentLabels[item.enrollment_status] : "Chưa xác định ghi danh"}</p>{item.included_in_evaluation === false && <p className="mt-1 text-xs text-pororo-ink/70">Ngoài diện đánh giá</p>}</div></div></td>
            <td className={`${tableStyles.numberCell} font-semibold`}>{scoreLabel(item.midterm_score)}</td>
            <td className={`${tableStyles.numberCell} font-semibold ${item.outcome_status === "passed" ? "text-green-800" : item.outcome_status === "failed" ? "text-red-700" : ""}`}>{scoreLabel(item.final_score)}</td>
            <td className={tableStyles.cell}><ResultBadge status={item.outcome_status} /></td>
            <td className={tableStyles.cell}><p className="line-clamp-2 max-w-80 break-words text-pororo-ink/75">{item.comment?.trim() ? item.comment : "Chưa nhận xét"}</p></td>
            <td className={tableStyles.actionCell}><Button variant="secondary" aria-label={`Chi tiết kết quả của ${item.student_name}`} onClick={() => setStudent(item)}>Chi tiết</Button></td>
          </tr>)}
      </DataTable>
      <Pagination page={page} pageSize={limit} total={data?.total ?? 0} itemCount={data?.items.length ?? 0} loading={loading} disabled={loading || Boolean(error)} ariaLabel="Phân trang kết quả học viên" onPageChange={(next) => changeView({ page: next })} onPageSizeChange={(next) => changeView({ limit: next, page: 1 })} />
      <p className="px-5 pb-4 text-xs leading-relaxed text-pororo-ink/75">Học viên đã hủy ghi danh vẫn được giữ để tra cứu. Phạm vi đánh giá tại thời điểm kết thúc lớp có thể khác trạng thái ghi danh hiện tại.</p>
    </div>
    {student && summary && <StudentResultModal item={student} summary={summary} onClose={() => setStudent(null)} />}
  </section>;
}
