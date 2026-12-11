import { Button } from "@/components/ui/button";
import { Modal } from "@/components/ui/modal";
import { AccountAvatar } from "@/features/admin/account-ui";
import { statusLabels } from "@/features/admin/class-ui";
import type { ClassResultSummary, StudentResultSummary } from "./result-types";
import { enrollmentLabels, ResultBadge, scoreLabel } from "./result-ui";

export default function StudentResultModal({ item, summary, onClose }: { item: StudentResultSummary; summary: ClassResultSummary; onClose: () => void }) {
  return <Modal title="Chi tiết kết quả học tập" size="wide" onClose={onClose} footer={<Button variant="secondary" onClick={onClose}>Đóng</Button>}>
    <div className="space-y-6 text-sm">
      <div className="flex flex-wrap items-start justify-between gap-3"><div className="flex min-w-0 items-center gap-3"><AccountAvatar name={item.student_name} large /><div className="min-w-0">
        <p className="break-words text-xl font-bold">{item.student_name}</p><p className="mt-1 break-all text-pororo-ink/75">{item.student_email}</p><p className="mt-1 break-words text-pororo-ink/75">Lớp {summary.class_name} · {item.enrollment_status ? enrollmentLabels[item.enrollment_status] : "Chưa xác định ghi danh"}</p>
      </div></div><ResultBadge status={item.outcome_status} /></div>
      <dl className="grid gap-4 sm:grid-cols-2">
        <div><dt className="text-pororo-ink/70">Khóa học</dt><dd className="mt-1 break-words font-semibold">{summary.course_name}</dd></div>
        <div><dt className="text-pororo-ink/70">{summary.teacher_source === "last_confirmed_session" ? "Giáo viên tại buổi xác nhận cuối" : "Giáo viên phụ trách"}</dt><dd className="mt-1 break-words font-semibold">{summary.teacher_name ?? "Chưa phân công"}</dd></div>
        <div><dt className="text-pororo-ink/70">Trạng thái lớp</dt><dd className="mt-1 font-semibold">{statusLabels[summary.class_status]}</dd></div>
        <div><dt className="text-pororo-ink/70">Phạm vi đánh giá</dt><dd className="mt-1 font-semibold">{item.included_in_evaluation === null ? "Chưa xác định" : item.included_in_evaluation ? "Thuộc diện đánh giá của lớp" : "Chỉ tra cứu lịch sử, ngoài diện đánh giá"}</dd></div>
      </dl>
      <dl className="grid grid-cols-1 gap-3 border-t border-pororo-border pt-5 sm:grid-cols-3">
        {[{ label: "Điểm giữa kỳ", value: item.midterm_score, color: "" }, { label: "Điểm cuối kỳ", value: item.final_score, color: item.outcome_status === "passed" ? "text-green-800" : item.outcome_status === "failed" ? "text-red-700" : "" }, { label: "Điểm chuẩn áp dụng", value: item.passing_score, color: "" }].map((tile) => <div key={tile.label} className="rounded-xl border border-pororo-border bg-pororo-content p-4 text-center"><dt className="text-pororo-ink/75">{tile.label}</dt><dd className={`mt-3 text-3xl font-bold tabular-nums ${tile.color}`}>{scoreLabel(tile.value)}</dd></div>)}
      </dl>
      <div><h3 className="font-bold">Nhận xét của giáo viên</h3><p className="mt-3 whitespace-pre-wrap break-words rounded-xl border border-pororo-border bg-pororo-content p-4 leading-relaxed">{item.comment?.trim() ? item.comment : "Chưa nhận xét"}</p></div>
      <p className="text-xs leading-relaxed text-pororo-ink/75">Kết quả cuối khóa được xác định dựa trên điểm cuối kỳ và điểm chuẩn của khóa học. Điểm giữa kỳ dùng để đánh giá quá trình.{summary.class_status !== "completed" ? " Lớp chưa kết thúc nên kết quả chưa được xác định chính thức." : !summary.passing_score_known ? " Lớp chưa có điểm chuẩn lịch sử đáng tin cậy để xác định kết quả." : " Điểm chuẩn của lớp được giữ tại thời điểm kết thúc."}</p>
    </div>
  </Modal>;
}
