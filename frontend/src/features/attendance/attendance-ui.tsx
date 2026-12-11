import { Button } from "@/components/ui/button";
import { AccountAvatar } from "@/features/admin/account-ui";
import { statusLabels, type ClassStatus } from "@/features/admin/class-ui";
import { ApiError } from "@/lib/api/admin-api";
import type { AttendanceSummary, ClassAttendanceSummary } from "./attendance-types";

const percentFormat = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 1 });
const countFormat = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 0 });
const tones = {
  good: { fill: "bg-pororo-attendance-good", text: "text-green-800", label: "Chuyên cần tốt" },
  attention: { fill: "bg-pororo-attendance-attention", text: "text-amber-800", label: "Cần quan tâm" },
  warning: { fill: "bg-pororo-attendance-warning", text: "text-red-700", label: "Cần đôn đốc" },
  not_evaluated: { fill: "bg-pororo-border", text: "text-pororo-ink/70", label: "Chưa thể đánh giá" },
};
const issueLabels: Record<AttendanceSummary["data_issues"][number], string> = {
  invalid_enrollment_history: "Lịch sử ghi danh chưa đủ hoặc không hợp lệ.",
  missing_enrollment_history: "Có điểm danh chưa liên kết được với ghi danh của lớp.",
  missing_attendance: "Thiếu bản ghi điểm danh hợp lệ.",
};

export function countLabel(value: number | null) {
  return typeof value === "number" && Number.isFinite(value) && value >= 0 ? countFormat.format(value) : "—";
}

export function AttendanceRate({ attendance, prominent = false, inline = false }: {
  attendance: AttendanceSummary; prominent?: boolean; inline?: boolean;
}) {
  if (attendance.data_status === "no_data") return <p className="text-sm text-pororo-ink/65">Chưa có dữ liệu</p>;
  if (attendance.data_status === "incomplete") return <div className="text-amber-800">
    <p className="inline-flex items-center gap-1.5 text-sm font-semibold"><svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" className="h-4 w-4 shrink-0"><path d="m12 3 10 18H2L12 3Z" /><path d="M12 9v4m0 3v1" /></svg>Thiếu dữ liệu</p>
    {attendance.data_issues.length > 0 && <p className="mt-1 text-xs leading-relaxed">{attendance.data_issues.map((issue) => issueLabels[issue]).join(" ")}</p>}
  </div>;
  const value = attendance.attendance_rate;
  if (value === null || !Number.isFinite(value) || value < 0 || value > 100) return <p className="text-sm text-pororo-ink/65">Chưa xác định tỷ lệ</p>;
  const tone = tones[attendance.warning_level];
  const label = `${percentFormat.format(value)}%`;
  return <div className={inline ? "grid min-w-36 grid-cols-[3.75rem_1fr] items-center gap-2" : "min-w-24"}>
    <p className={`font-bold tabular-nums ${tone.text} ${prominent ? "text-2xl" : "text-sm"}`}>{label}</p>
    <div role="progressbar" aria-label="Tỷ lệ tham gia" aria-valuemin={0} aria-valuemax={100} aria-valuenow={value} aria-valuetext={`${label} · ${tone.label}`} className={`h-1.5 overflow-hidden rounded-full bg-pororo-border/60 ${inline ? "" : "mt-1"}`}>
      <div className={`h-full rounded-full ${tone.fill}`} style={{ width: `${value}%` }} />
    </div>
  </div>;
}

export function ClassStatusBadge({ status, label }: { status: ClassStatus; label?: string }) {
  const colors = { pending: "bg-amber-100 text-amber-800", ongoing: "bg-green-100 text-green-800", completed: "bg-slate-100 text-slate-600", cancelled: "bg-red-100 text-red-800" };
  return <span className={`inline-flex whitespace-nowrap rounded-full px-3 py-1 text-xs font-semibold ${colors[status]}`}>{label ?? statusLabels[status]}</span>;
}

export function TeacherIdentity({ item }: { item: Pick<ClassAttendanceSummary, "teacher_name" | "teacher_source"> }) {
  if (!item.teacher_name) return <p className="text-sm text-pororo-ink/65">Chưa phân công</p>;
  return <div className="flex min-w-40 items-center gap-2"><AccountAvatar name={item.teacher_name} /><div className="min-w-0">
    <p className="break-words text-sm font-semibold">{item.teacher_name}</p>
    {item.teacher_source === "last_confirmed_session" && <p className="mt-1 text-xs text-pororo-ink/70">Giáo viên tại buổi xác nhận cuối</p>}
  </div></div>;
}

export function attendanceError(error: unknown): string {
  if (error instanceof TypeError) return "Không kết nối được máy chủ. Vui lòng kiểm tra kết nối và thử lại.";
  if (error instanceof ApiError && error.status === 403) return "Bạn không có quyền xem thống kê điểm danh.";
  if (error instanceof ApiError && error.status === 503) return "Hệ thống đang bận. Vui lòng thử tải lại sau.";
  return error instanceof Error ? error.message : "Không thể tải dữ liệu điểm danh. Vui lòng thử lại.";
}

export function AttendanceLoadError({ message, onRetry }: { message: string; onRetry: () => void }) {
  return <div role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800"><p>{message}</p><Button variant="secondary" className="mt-3" onClick={onRetry}>Thử tải lại</Button></div>;
}
