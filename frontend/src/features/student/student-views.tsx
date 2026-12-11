"use client";

import { useEffect, useState } from "react";
import { loadApiOptions } from "@/lib/api/admin-api";
import type { StudentView } from "@/features/portal/portal-menu";
import { errorMessage, outcomeLabels, panelClass } from "@/components/shared/portal-shared";
import StudentAttendance from "@/features/student/student-attendance";
import StudentClasses from "@/features/student/student-classes";
import StudentTimetable from "@/features/student/student-timetable";

type Progress = {
  class_id: string; class_name: string;
  passing_score: number | string | null; outcome_status: string;
  result: { midterm_score: number | string | null; final_score: number | string | null; comment: string | null } | null;
};

export function StudentScreen({ token, view, initialClassId, onNavigate }: {
  token: string;
  view: StudentView;
  initialClassId: string;
  onNavigate: (view: StudentView, classId?: string) => void;
}) {
  const [progress, setProgress] = useState<Progress[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    if (view !== "my-results") return;
    const controller = new AbortController();
    loadApiOptions<Progress>(token, "/learning-progress/me", controller.signal)
      .then((items) => { if (!controller.signal.aborted) { setProgress(items); setError(""); } })
      .catch((error: unknown) => { if (!controller.signal.aborted) setError(errorMessage(error)); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [token, view]);

  if (view === "my-classes") return <StudentClasses token={token} initialClassId={initialClassId} onNavigate={onNavigate} />;
  if (view === "timetable") return <StudentTimetable token={token} initialClassId={initialClassId} />;
  if (view === "my-attendance") return <StudentAttendance token={token} initialClassId={initialClassId} />;

  const results = initialClassId ? progress.filter((item) => item.class_id === initialClassId) : progress;
  return <section className={panelClass} aria-busy={loading}>
    <h2 className="text-xl font-extrabold text-[#064B60]">Kết quả học tập</h2>
    {loading && <p role="status">Đang tải dữ liệu...</p>}{error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-red-700">{error}</p>}
    {!loading && !error && view === "my-results" && <div className="overflow-x-auto"><table className="w-full min-w-[700px] text-left text-sm"><thead className="bg-[#D9F1F4]"><tr>{["Lớp", "Giữa kỳ", "Cuối kỳ", "Điểm chuẩn", "Kết quả", "Nhận xét"].map((label) => <th key={label} className="p-3">{label}</th>)}</tr></thead><tbody>{results.map((item) => <tr key={item.class_id} className="border-b"><td className="p-3 font-semibold">{item.class_name}</td><td className="p-3">{item.result?.midterm_score ?? "—"}</td><td className="p-3">{item.result?.final_score ?? "—"}</td><td className="p-3">{item.passing_score ?? "—"}</td><td className="p-3">{outcomeLabels[item.outcome_status] ?? item.outcome_status}</td><td className="p-3">{item.result?.comment || "—"}</td></tr>)}{results.length === 0 && <tr><td colSpan={6} className="p-3">Chưa có kết quả học tập.</td></tr>}</tbody></table></div>}
  </section>;
}
