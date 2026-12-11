import { ApiError } from "@/lib/api/admin-api";
import type { ClassResultSummary, EvaluationProgress, OutcomeStatus, TeachingIssue } from "./result-types";

const percentFormat = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 1 });
const scoreFormat = new Intl.NumberFormat("vi-VN", { minimumFractionDigits: 1, maximumFractionDigits: 2 });
export function scoreLabel(value: number | string | null) {
  return value !== null && Number.isFinite(Number(value)) ? scoreFormat.format(Number(value)) : "—";
}
export const outcomeLabels: Record<OutcomeStatus, string> = { in_progress: "Đang học", passed: "Đạt", failed: "Không đạt", not_evaluated: "Chưa đánh giá" };
const outcomeColors: Record<OutcomeStatus, string> = {
  in_progress: "bg-pororo-hover text-pororo-ink", passed: "bg-green-100 text-green-800",
  failed: "bg-red-100 text-red-800", not_evaluated: "bg-amber-100 text-amber-800",
};
export function ResultBadge({ status }: { status: OutcomeStatus }) {
  return <span className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-3 py-1 text-xs font-semibold ${outcomeColors[status]}`}><span aria-hidden="true" className="h-1.5 w-1.5 rounded-full bg-current" />{outcomeLabels[status]}</span>;
}
export const enrollmentLabels = { active: "Đang ghi danh", cancelled: "Đã hủy ghi danh" };
export function DropoutBadge({ droppedOut }: { droppedOut?: boolean }) {
  return droppedOut ? <span className="inline-flex rounded-full bg-red-100 px-3 py-1 text-xs font-semibold text-red-800">Bỏ học</span> : null;
}
export const teachingIssueLabels: Record<TeachingIssue, string> = {
  missing_session_target: "Chưa cố định chỉ tiêu số buổi giảng dạy.",
  session_count_mismatch: "Số buổi đã xác nhận chưa khớp chỉ tiêu của lớp.",
  scheduled_sessions: "Còn buổi đã xếp lịch chưa được xử lý.",
  unconfirmed_sessions: "Còn buổi hoàn thành chưa có xác nhận giảng dạy.",
  invalid_confirmed_sessions: "Có buổi đã xác nhận nhưng chưa qua giờ kết thúc thực tế.",
  attendance_conflict_sessions: "Dữ liệu điểm danh của một số buổi chưa nhất quán.",
};
export function resultError(error: unknown): string {
  if (error instanceof TypeError) return "Không kết nối được máy chủ. Vui lòng kiểm tra kết nối và thử lại.";
  if (error instanceof ApiError) {
    if (error.status === 403) return "Bạn không có quyền xem hoặc cập nhật thông tin này.";
    if (error.status === 503) return "Hệ thống đang bận. Vui lòng thử lại; dữ liệu đang nhập được giữ nguyên.";
    if (error.detail && typeof error.detail === "object" && "message" in error.detail && typeof error.detail.message === "string") return error.detail.message;
  }
  return error instanceof Error ? error.message : "Không thể tải dữ liệu kết quả học tập.";
}

export function ProgressBar({ rate, label, complete = false }: { rate: number; label: string; complete?: boolean }) {
  return <div role="progressbar" aria-label={label} aria-valuemin={0} aria-valuemax={100} aria-valuenow={rate} aria-valuetext={`${percentFormat.format(rate)}%`} className="h-1.5 overflow-hidden rounded-full bg-pororo-border/60">
    <div className={`h-full rounded-full ${complete ? "bg-green-600" : "bg-pororo-active"}`} style={{ width: `${rate}%` }} />
  </div>;
}

const progressLabels: Record<EvaluationProgress["status"], string> = {
  not_due: "Chưa đến giai đoạn", not_started: "Chưa nhập", in_progress: "Đang thực hiện", complete: "Hoàn tất", no_students: "Không có học viên", unknown: "Chưa xác định",
};
export function EvaluationMetric({ label, progress, compact = false }: { label: string; progress: EvaluationProgress; compact?: boolean }) {
  const rate = progress.completion_rate;
  const hasRate = rate !== null && Number.isFinite(rate) && rate >= 0 && rate <= 100 && ["not_started", "in_progress", "complete"].includes(progress.status);
  const counts = `${progress.completed ?? "—"}/${progress.total ?? "—"}`;
  const color = progress.status === "complete" ? "text-green-800" : "text-pororo-ink";
  if (compact) return <div className="grid grid-cols-[4.5rem_minmax(5rem,1fr)_auto] items-center gap-2 text-xs">
    <span className="text-pororo-ink/75">{label}</span>
    {hasRate ? <><ProgressBar rate={rate} label={label} complete={progress.status === "complete"} /><span className={`min-w-9 text-right font-semibold tabular-nums ${color}`}><span className="sr-only">{progressLabels[progress.status]}: </span>{counts}</span></>
      : <p className="col-span-2 text-pororo-ink/70">{progressLabels[progress.status]}{progress.completed !== null && progress.completed > 0 ? ` · Đã ghi nhận ${counts}` : ""}</p>}
  </div>;
  return <div className="min-w-0 space-y-2"><p className="text-sm text-pororo-ink/75">{label}</p>
    <p className={color}>{hasRate ? <><strong className="text-2xl tabular-nums">{counts}</strong><span className="ml-2 text-sm tabular-nums">({percentFormat.format(rate)}%)</span></> : <span className="text-sm font-semibold">{progressLabels[progress.status]}{progress.completed !== null && progress.completed > 0 ? ` · Đã ghi nhận ${counts}` : ""}</span>}</p>
    {hasRate && <ProgressBar rate={rate} label={label} complete={progress.status === "complete"} />}
    {hasRate && <p className="text-xs text-pororo-ink/70">{progressLabels[progress.status]}</p>}
  </div>;
}

export function PassRate({ item }: { item: ClassResultSummary }) {
  if (item.class_status !== "completed") return <p className="text-sm text-pororo-ink/65">Chưa kết thúc</p>;
  if (!item.evaluation_scope_known || !item.passing_score_known) return <p className="text-sm text-pororo-ink/65">Chưa xác định</p>;
  const rate = item.pass_rate;
  if (rate === null || !Number.isFinite(rate) || rate < 0 || rate > 100) return <p className="text-sm text-pororo-ink/65">{item.officially_evaluated === 0 ? "Chưa đánh giá" : "Chưa xác định"}</p>;
  return <div className="min-w-28 space-y-1"><p className="text-xl font-bold tabular-nums text-green-800">{percentFormat.format(rate)}%</p><ProgressBar rate={rate} label="Tỷ lệ đạt chính thức" complete />
    <p className="text-xs text-pororo-ink/75">{item.passed ?? "—"} đạt / {item.officially_evaluated ?? "—"} đã đánh giá</p>
  </div>;
}
