"use client";

import { useEffect, useState, type ReactNode } from "react";
import { NavIcon } from "@/components/layout/admin-sidebar";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/form-controls";
import { Modal } from "@/components/ui/modal";
import type { AttendanceSummary } from "@/features/attendance/attendance-types";
import { AttendanceLoadError, AttendanceRate, ClassStatusBadge, attendanceError, countLabel } from "@/features/attendance/attendance-ui";
import { ProgressBar, DropoutBadge } from "@/features/learning-results/result-ui";
import type { StudentView } from "@/features/portal/portal-menu";
import { formatDate, patternLabels, shiftLabels, vietnamToday, type ShiftCode, type StudyPattern } from "@/features/scheduling/schedule-utils";
import { apiRequest, loadApiOptions } from "@/lib/api/admin-api";
import { ReservationBadge, ReservationNotice, StudentReservationModal } from "@/features/reservations/student-reservation";
import type { CourseReservation, ReservationOption, StudentReservations } from "@/features/reservations/reservation-types";

type MyClass = {
  is_dropped_out: boolean;
  class_id: string;
  class_name: string;
  course_id: string;
  course_name: string;
  teacher_name: string | null;
  teacher_source: "current_assignment" | "last_confirmed_session" | null;
  class_status: "pending" | "ongoing" | "completed" | "cancelled";
  enrollment_status: "active" | "cancelled" | null;
  study_pattern: StudyPattern;
  shift_code: ShiftCode;
  start_date: string | null;
  end_date: string | null;
  required_sessions: number | null;
  confirmed_sessions: number;
  remaining_to_complete: number | null;
  attendance: AttendanceSummary;
};
const phases = {
  ongoing: { label: "Đang học", order: 0, color: "bg-green-50" },
  preparing: { label: "Chuẩn bị học", order: 1, color: "bg-pororo-header" },
  pending: { label: "Chờ mở", order: 2, color: "bg-amber-50" },
  completed: { label: "Đã kết thúc", order: 3, color: "bg-slate-50" },
  cancelled: { label: "Đã hủy", order: 4, color: "bg-red-50" },
};
type Phase = keyof typeof phases;
type Navigate = (view: StudentView, classId?: string) => void;
const filters: readonly ("all" | Phase)[] = ["all", "ongoing", "preparing", "pending", "completed", "cancelled"];
const path = "/learning-progress/me/classes";

function phaseOf(item: MyClass, today: string): Phase {
  return item.class_status === "ongoing" && item.start_date && item.start_date > today ? "preparing" : item.class_status;
}

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return <div className="grid grid-cols-[minmax(0,2fr)_minmax(0,3fr)] gap-3 py-2">
    <dt className="text-pororo-ink/75">{label}</dt>
    <dd className="wrap-anywhere font-semibold">{children}</dd>
  </div>;
}

function ClassFacts({ item, detailed = false }: { item: MyClass; detailed?: boolean }) {
  const start = item.start_date ? formatDate(item.start_date) : "Chưa xác định";
  const end = item.end_date ? formatDate(item.end_date) : "Chưa xác định";
  return <dl className="divide-y divide-pororo-border/60 text-sm">
    <Fact label="Giáo viên">{item.teacher_name ?? "Chưa phân công"}{item.teacher_source === "last_confirmed_session" && <span className="block text-xs font-normal text-pororo-ink/75">Theo buổi xác nhận cuối</span>}</Fact>
    {detailed && <Fact label="Ghi danh">{item.enrollment_status === "active" ? "Đang ghi danh" : item.enrollment_status === "cancelled" ? "Đã hủy ghi danh" : "Chưa xác định"}</Fact>}
    <Fact label="Lịch học">{patternLabels[item.study_pattern]}<span className="block font-normal">{shiftLabels[item.shift_code]}</span></Fact>
    {detailed ? <><Fact label="Ngày bắt đầu">{start}</Fact><Fact label="Ngày kết thúc dự kiến">{end}</Fact></>
      : <Fact label="Thời gian dự kiến">{item.start_date && item.end_date ? start + " – " + end : "Chưa xác định"}</Fact>}
  </dl>;
}

function TeachingProgress({ item }: { item: MyClass }) {
  const required = item.required_sessions;
  return <div className="space-y-2">
    <p className="text-xl font-bold tabular-nums">{countLabel(item.confirmed_sessions)}/{countLabel(required)} buổi</p>
    {required === null ? <p className="text-xs text-pororo-ink/75">Chưa chốt chỉ tiêu</p>
      : <ProgressBar label={"Tiến độ giảng dạy lớp " + item.class_name} rate={Math.min(100, item.confirmed_sessions / required * 100)} complete={item.confirmed_sessions >= required} />}
  </div>;
}

function ClassNotice({ item, phase }: { item: MyClass; phase: Phase }) {
  if (phase === "cancelled") return <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-800">Lớp đã hủy. Lịch sử học tập được giữ nguyên. Xem mục Đăng ký khóa học để theo dõi yêu cầu và lý do.</p>;
  if (phase === "pending") return <p className="rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-800">
    {item.confirmed_sessions > 0 ? "Lớp đang chờ khai giảng và có buổi đã xác nhận trong lịch sử." : "Lớp đang chờ khai giảng."}
  </p>;
  if (phase === "preparing" && item.start_date) return <p className="rounded-lg bg-pororo-header px-3 py-2 text-sm">Lớp bắt đầu ngày {formatDate(item.start_date)}.</p>;
  if (item.attendance.data_status === "complete" && item.attendance.attendance_rate === 100) return <p className="rounded-lg bg-green-50 px-3 py-2 text-sm text-green-800">Bạn đã có mặt trong tất cả các buổi cần điểm danh.</p>;
  return null;
}

function ClassCard({ item, phase, reservation, option, onReserve, onOpen }: { item: MyClass; phase: Phase; reservation?: CourseReservation; option?: ReservationOption; onReserve: (option: ReservationOption) => void; onOpen: () => void }) {
  return <article className="flex min-w-0 flex-col overflow-hidden rounded-2xl border border-pororo-border bg-pororo-card shadow-sm">
    <div className={"flex flex-wrap items-start justify-between gap-3 border-b border-pororo-border/60 p-4 " + phases[phase].color}>
      <div className="flex min-w-0 items-start gap-3">
        <span className="grid size-11 shrink-0 place-items-center rounded-xl bg-pororo-hover text-pororo-active"><NavIcon name="book" /></span>
        <div className="min-w-0"><h3 className="wrap-anywhere text-xl font-extrabold">{item.class_name}</h3><p className="mt-0.5 wrap-anywhere text-sm text-pororo-ink/75">{item.course_name}</p></div>
      </div>
      <div className="flex flex-wrap gap-1.5">
        {reservation?.status === "active" ? <ReservationBadge reservation={reservation} /> : <ClassStatusBadge status={item.class_status} label={phases[phase].label} />}
        <DropoutBadge droppedOut={item.is_dropped_out} />
        {item.enrollment_status === "cancelled" && <span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-semibold text-slate-700">{reservation?.status === "active" ? "Ghi danh kết thúc để bảo lưu" : "Đã hủy ghi danh"}</span>}
      </div>
    </div>
    <div className="flex flex-1 flex-col gap-4 p-4">
      <ClassFacts item={item} />
      <div className="grid grid-cols-2 gap-3 rounded-xl border border-pororo-border/60 bg-pororo-content p-3">
        <div className="min-w-0 space-y-2"><h4 className="text-sm font-semibold">Tiến độ giảng dạy</h4><TeachingProgress item={item} /></div>
        <div className="min-w-0 space-y-2 border-l border-pororo-border/60 pl-3"><h4 className="text-sm font-semibold">Chuyên cần cá nhân</h4>
          <AttendanceRate attendance={item.attendance} />
          {item.attendance.total_required !== null && item.attendance.total_required > 0 && <p className="text-xs tabular-nums text-pororo-ink/75">{countLabel(item.attendance.present)}/{countLabel(item.attendance.total_required)} buổi có mặt</p>}
        </div>
      </div>
      <ClassNotice item={item} phase={phase} />
      {reservation && <ReservationNotice reservation={reservation} />}
      {option?.can_request && <Button variant="secondary" aria-label={`Yêu cầu bảo lưu lớp ${item.class_name}`} onClick={() => onReserve(option)}>Yêu cầu bảo lưu</Button>}
      {option && !option.can_request && !reservation && <p className="text-xs text-pororo-ink/75">{option.blockers.join(" ")}</p>}
      <Button variant={phase === "ongoing" && item.enrollment_status === "active" ? "primary" : "secondary"} className="mt-auto w-full"
        aria-label={"Xem chi tiết lớp " + item.class_name} onClick={onOpen}>Xem chi tiết lớp</Button>
    </div>
  </article>;
}

function ClassDetails({ token, classId, today, onClose, onNavigate }: {
  token: string; classId: string; today: string; onClose: () => void; onNavigate: Navigate;
}) {
  const [item, setItem] = useState<MyClass | null>(null);
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    apiRequest<MyClass>(token, path + "/" + encodeURIComponent(classId), { signal: controller.signal })
      .then((value) => { if (!controller.signal.aborted) setItem(value); })
      .catch((cause: unknown) => { if (!controller.signal.aborted) setError(attendanceError(cause)); });
    return () => controller.abort();
  }, [token, classId, revision]);

  return <Modal title="Chi tiết lớp học" onClose={onClose} footer={<div className="flex w-full flex-wrap justify-end gap-2">
    {item && <>
      {item.enrollment_status === "active" && <Button variant="secondary" onClick={() => onNavigate("timetable", item.class_id)}>Thời khóa biểu</Button>}
      <Button variant="secondary" onClick={() => onNavigate("my-attendance", item.class_id)}>Chuyên cần</Button>
      <Button variant="secondary" onClick={() => onNavigate("my-results", item.class_id)}>Kết quả học tập</Button>
    </>}
    <Button onClick={onClose}>Đóng</Button>
  </div>}>
    {error ? <AttendanceLoadError message={error} onRetry={() => { setError(""); setRevision((value) => value + 1); }} />
      : !item ? <p role="status">Đang tải chi tiết lớp học…</p> : <div className="space-y-5">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div className="min-w-0"><h3 className="wrap-anywhere text-lg font-bold">{item.class_name}</h3><p className="wrap-anywhere text-sm text-pororo-ink/75">{item.course_name}</p></div>
          <ClassStatusBadge status={item.class_status} label={phases[phaseOf(item, today)].label} />
          <DropoutBadge droppedOut={item.is_dropped_out} />
        </div>
        <ClassFacts item={item} detailed />
        <section className="space-y-3 rounded-xl border border-pororo-border bg-pororo-content p-4">
          <h3 className="font-bold">Tiến độ giảng dạy</h3>
          <TeachingProgress item={item} />
          <p className="text-sm text-pororo-ink/75">{item.remaining_to_complete === null ? "Chưa xác định số buổi còn lại." : "Còn " + countLabel(item.remaining_to_complete) + " buổi cần hoàn thành."}</p>
        </section>
        <section className="space-y-3 rounded-xl border border-pororo-border p-4">
          <h3 className="font-bold">Chuyên cần cá nhân</h3>
          <AttendanceRate attendance={item.attendance} prominent />
          <dl className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
            {([
              ["Cần điểm danh", item.attendance.total_required], ["Có mặt", item.attendance.present],
              ["Vắng mặt", item.attendance.absent], ["Có phép", item.attendance.excused],
            ] as const).map(([label, value]) => <div key={label}><dt className="text-xs text-pororo-ink/75">{label}</dt><dd className="mt-1 font-bold tabular-nums">{countLabel(value)}</dd></div>)}
          </dl>
          {(item.attendance.missing ?? 0) > 0 && <p className="text-sm text-amber-800">Còn {countLabel(item.attendance.missing)} buổi chưa ghi nhận điểm danh.</p>}
        </section>
        <ClassNotice item={item} phase={phaseOf(item, today)} />
      </div>}
  </Modal>;
}

export default function StudentClasses({ token, initialClassId, onNavigate }: { token: string; initialClassId: string; onNavigate: Navigate }) {
  const [items, setItems] = useState<MyClass[] | null>(null);
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);
  const [filter, setFilter] = useState<(typeof filters)[number]>("all");
  const [search, setSearch] = useState("");
  const [selected, setSelected] = useState<string | null>(initialClassId || null);
  const [today, setToday] = useState(() => vietnamToday());
  const [reservations, setReservations] = useState<StudentReservations | null>(null);
  const [reserve, setReserve] = useState<ReservationOption | null>(null);
  const [notice, setNotice] = useState("");

  useEffect(() => {
    const timer = window.setInterval(() => setToday(vietnamToday()), 60_000);
    return () => window.clearInterval(timer);
  }, []);
  useEffect(() => {
    const controller = new AbortController();
    Promise.all([loadApiOptions<MyClass>(token, path, controller.signal), apiRequest<StudentReservations>(token, "/student/course-reservations", { signal: controller.signal })])
      .then(([value, history]) => { if (!controller.signal.aborted) { setItems(value); setReservations(history); } })
      .catch((cause: unknown) => { if (!controller.signal.aborted) setError(attendanceError(cause)); });
    return () => controller.abort();
  }, [token, revision]);

  const counts: Record<Phase, number> = { ongoing: 0, preparing: 0, pending: 0, completed: 0, cancelled: 0 };
  const term = search.trim().toLocaleLowerCase("vi");
  const visible = (items ?? []).map((item) => {
    const phase = phaseOf(item, today);
    counts[phase]++;
    return { item, phase };
  }).filter(({ item, phase }) =>
    (filter === "all" || filter === phase) && (item.class_name + " " + item.course_name).toLocaleLowerCase("vi").includes(term),
  ).sort((a, b) => phases[a.phase].order - phases[b.phase].order);

  return <section className="min-w-0 space-y-5 rounded-2xl border border-pororo-border bg-pororo-card p-4 text-pororo-ink shadow-sm sm:p-6">
    <div className="flex items-center gap-3">
      <span className="grid size-12 shrink-0 place-items-center rounded-xl bg-pororo-hover text-pororo-active"><NavIcon name="book" className="size-7" /></span>
      <div className="min-w-0"><h2 className="text-2xl font-extrabold sm:text-[28px]">Lớp học của tôi</h2><p className="mt-1 text-sm text-pororo-ink/75">Theo dõi các lớp bạn đã đăng ký và quá trình học tập.</p></div>
    </div>
    {notice && <p role="status" className="rounded-lg bg-green-50 p-3 text-sm text-green-800">{notice}</p>}
    {items && items.length > 0 && <div className="flex flex-wrap items-center justify-between gap-3">
      <div role="group" aria-label="Lọc theo trạng thái lớp" className="flex flex-wrap gap-2">
        {filters.map((option) => <Button key={option} variant={filter === option ? "primary" : "secondary"} className="rounded-full!" aria-pressed={filter === option} onClick={() => setFilter(option)}>
          {option === "all" ? "Tất cả (" + items.length + ")" : phases[option].label + " (" + counts[option] + ")"}
        </Button>)}
      </div>
      <Input aria-label="Tìm tên lớp hoặc khóa học" name="my-class-search" type="search" autoComplete="off" placeholder="Tìm lớp hoặc khóa học…" className="sm:w-56!" value={search} onChange={(event) => setSearch(event.target.value)} />
    </div>}
    <div aria-busy={!items && !error}>
      {error ? <AttendanceLoadError message={error} onRetry={() => { setError(""); setRevision((value) => value + 1); }} />
        : !items ? <p role="status" className="text-sm">Đang tải lớp học…</p>
          : items.length === 0 ? <div className="space-y-3 rounded-xl bg-pororo-content p-5"><p>Bạn chưa ghi danh lớp nào.</p><Button onClick={() => onNavigate("registration")}>Xem lớp có thể đăng ký</Button></div>
            : !visible.length ? <p role="status" className="text-sm text-pororo-ink/75">Không có lớp phù hợp với bộ lọc.</p>
              : <div className="grid gap-4 [grid-template-columns:repeat(auto-fit,minmax(min(100%,24rem),1fr))]">
                {visible.map(({ item, phase }) => <ClassCard key={item.class_id} item={item} phase={phase}
                  reservation={reservations?.items.find((row) => row.original_class_id === item.class_id)} option={reservations?.options.find((row) => row.class_id === item.class_id)}
                  onReserve={setReserve} onOpen={() => setSelected(item.class_id)} />)}
              </div>}
    </div>
    {selected && <ClassDetails key={selected} token={token} classId={selected} today={today} onClose={() => setSelected(null)} onNavigate={onNavigate} />}
    {reserve && <StudentReservationModal token={token} option={reserve} onClose={() => { setReserve(null); setRevision((v) => v + 1); }} onSent={() => { setReserve(null); setNotice("Đã gửi yêu cầu bảo lưu, đang chờ xét duyệt."); setRevision((v) => v + 1); }} />}
  </section>;
}
