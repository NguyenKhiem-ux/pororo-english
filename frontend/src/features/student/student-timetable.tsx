"use client";

import { useEffect, useMemo, useState } from "react";
import { NavIcon } from "@/components/layout/admin-sidebar";
import { errorMessage, panelClass } from "@/components/shared/portal-shared";
import { Button } from "@/components/ui/button";
import { DataTable, type DataTableColumn } from "@/components/ui/data-table";
import { Input, Select } from "@/components/ui/form-controls";
import { Modal } from "@/components/ui/modal";
import { Pagination } from "@/components/ui/pagination";
import { focusRing, tableStyles } from "@/components/ui/styles";
import { SessionBadge, sessionState, sessionStates } from "@/features/scheduling/admin-session-ui";
import {
  addDays, classDays, formatDate, mondayOf, shiftShortLabels, vietnamToday, weekdayLabel,
  type ManagedSession, type ShiftCode, type StudyPattern,
} from "@/features/scheduling/schedule-utils";
import { WeeklyScheduleGrid } from "@/features/scheduling/weekly-schedule-grid";
import { apiRequest, loadApiOptions } from "@/lib/api/admin-api";

type TimetableClass = {
  class_id: string; class_name: string; course_name: string; enrollment_status: "active" | "cancelled" | null;
  start_date: string | null; end_date: string | null; study_pattern: StudyPattern; shift_code: ShiftCode;
};

const columns: DataTableColumn[] = [
  { key: "index", label: "STT", className: "w-12 text-center" },
  { key: "date", label: "Ngày / Ca", className: "whitespace-nowrap" },
  { key: "class", label: "Lớp học" },
  { key: "teacher", label: "Giáo viên" },
  { key: "room", label: "Phòng học" },
  { key: "kind", label: "Loại buổi", className: "whitespace-nowrap" },
  { key: "status", label: "Trạng thái", className: "whitespace-nowrap" },
  { key: "actions", label: "Thao tác", className: "text-center whitespace-nowrap" },
];
const cell = `${tableStyles.cell} align-middle`;
const metadataMissing = "Chưa có thông tin";
const emptyWeek: readonly ManagedSession[] = [];
const sessionKinds = {
  regular: { label: "Chính khóa", tone: "bg-pororo-hover text-pororo-ink" },
  makeup: { label: "Học bù", tone: "bg-blue-100 text-blue-800" },
};

function sessionTime(item: ManagedSession) {
  return `${item.start_time.slice(0, 5)}–${item.end_time.slice(0, 5)}`;
}

function referenceOnly(item: ManagedSession, englishClass?: TimetableClass) {
  if (item.class_status === "pending") return "Lớp chưa khai giảng. Buổi này chỉ để tra cứu.";
  if (item.status !== "scheduled" || item.confirmed_at) return null;
  if (item.class_status === "completed") return "Lớp đã kết thúc. Buổi này chỉ để tra cứu.";
  if (!englishClass) return null;
  const { start_date: start, end_date: end, study_pattern: pattern, shift_code: shift } = englishClass;
  if (!start || item.session_date < start || (!item.makeup_for_session_id && (
    !end || item.session_date > end || shift !== item.shift_code || !classDays(mondayOf(item.session_date), pattern).includes(item.session_date)
  ))) return "Buổi này không khớp lịch giảng dạy của lớp. Hãy liên hệ trung tâm để xác nhận.";
  return null;
}

function SessionKind({ item }: { item: ManagedSession }) {
  const { label, tone } = sessionKinds[item.makeup_for_session_id ? "makeup" : "regular"];
  return <span className={`inline-block whitespace-nowrap rounded-full px-2.5 py-1 text-xs font-semibold ${tone}`}>{label}</span>;
}

function StudentSessionStatus({ item, at }: { item: ManagedSession; at: number }) {
  return <SessionBadge item={item} at={at} label={sessionState(item, at) === "taught" ? "Đã xác nhận" : undefined} />;
}

function StudentSessionDetail({ item, englishClass, original, at, onClose }: {
  item: ManagedSession; englishClass?: TimetableClass; original?: ManagedSession; at: number; onClose: () => void;
}) {
  const state = sessionState(item, at);
  const note = referenceOnly(item, englishClass);
  return <Modal title="Chi tiết buổi học" onClose={onClose} footer={<Button variant="secondary" onClick={onClose}>Đóng</Button>}>
    <div className="space-y-4 text-sm">
      <div>
        <h3 className="wrap-anywhere text-lg font-bold">{item.class_name}</h3>
        {englishClass?.course_name && <p className="mt-1 wrap-anywhere text-pororo-ink/75">{englishClass.course_name}</p>}
      </div>
      <div className="flex flex-wrap gap-2"><SessionKind item={item} /><StudentSessionStatus item={item} at={at} /></div>
      <dl className="grid gap-4 rounded-lg bg-pororo-content p-4 sm:grid-cols-2">
        {[
          ["Ngày học", `${weekdayLabel(item.session_date)}, ${formatDate(item.session_date)}`],
          ["Ca học", `${shiftShortLabels[item.shift_code]} · ${sessionTime(item)}`],
          ["Giáo viên", item.teacher_name || metadataMissing],
          ["Phòng thực tế", item.room_name || metadataMissing],
        ].map(([label, value]) => <div key={label} className="min-w-0"><dt className="text-xs text-pororo-ink/75">{label}</dt><dd className="mt-1 wrap-anywhere font-semibold">{value}</dd></div>)}
      </dl>
      {state === "cancelled" ? <div className="space-y-1 rounded-lg bg-red-50 p-3 text-red-800">
        <p className="font-semibold">Buổi học đã bị hủy. Bạn không cần đến lớp vào buổi này.</p>
        {item.cancellation_reason && <p className="wrap-anywhere whitespace-pre-wrap">Lý do hủy — {item.cancellation_reason}</p>}
      </div> : note || state === "awaiting" || state === "review" ? <p className="rounded-lg bg-amber-50 p-3 text-amber-800">
        {note ?? (state === "awaiting" ? "Buổi học đã qua giờ kết thúc và đang chờ xác nhận." : "Buổi học chưa có thông tin xác nhận.")}
      </p> : null}
      {original && <p className="text-pororo-ink/75">Học bù cho buổi {weekdayLabel(original.session_date)}, {formatDate(original.session_date)} · {sessionTime(original)}.</p>}
    </div>
  </Modal>;
}

export default function StudentTimetable({ token, initialClassId }: { token: string; initialClassId: string }) {
  const [week, setWeek] = useState(() => mondayOf(vietnamToday()));
  const [mode, setMode] = useState<"week" | "list">("week");
  const [classId, setClassId] = useState(initialClassId);
  const [day, setDay] = useState("");
  const [requestedPage, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [revision, setRevision] = useState(0);
  const [weekData, setWeekData] = useState<{ key: string; items: ManagedSession[]; error: string } | null>(null);
  const [classData, setClassData] = useState<{ key: string; items: TimetableClass[]; error: string } | null>(null);
  const [detail, setDetail] = useState<ManagedSession | null>(null);
  const [at, setAt] = useState(() => Date.now());
  const classKey = `${token}|${revision}`;
  const weekKey = `${classKey}|${week}`;
  const loading = weekData?.key !== weekKey;
  const currentClasses = classData?.key === classKey ? classData : null;
  const error = loading ? "" : weekData.error;
  const sessions = loading ? emptyWeek : weekData.items;
  const today = vietnamToday(at);
  const days = Array.from({ length: 7 }, (_, index) => addDays(week, index));

  useEffect(() => {
    const controller = new AbortController();
    apiRequest<{ items: ManagedSession[] }>(token, `/scheduling/week?week_start=${week}`, { signal: controller.signal })
      .then(({ items }) => { if (!controller.signal.aborted) setWeekData({ key: weekKey, items, error: "" }); })
      .catch((cause: unknown) => { if (!controller.signal.aborted) setWeekData({ key: weekKey, items: [], error: errorMessage(cause) }); });
    return () => controller.abort();
  }, [token, week, weekKey]);

  useEffect(() => {
    const controller = new AbortController();
    loadApiOptions<TimetableClass>(token, "/learning-progress/me/classes", controller.signal)
      .then((items) => { if (!controller.signal.aborted) setClassData({ key: classKey, items, error: "" }); })
      .catch((cause: unknown) => { if (!controller.signal.aborted) setClassData({ key: classKey, items: [], error: errorMessage(cause) }); });
    return () => controller.abort();
  }, [token, classKey]);

  useEffect(() => {
    const timer = window.setInterval(() => setAt(Date.now()), 30_000);
    return () => window.clearInterval(timer);
  }, []);

  const classes = useMemo(() => new Map((currentClasses?.items ?? []).filter((item) => item.enrollment_status === "active").map((item) => [item.class_id, item])), [currentClasses]);
  const classOptions = useMemo(() => {
    const options = new Map(Array.from(classes.values(), (item) => [item.class_id, item.class_name]));
    for (const item of sessions) options.set(item.class_id, item.class_name);
    return options;
  }, [classes, sessions]);
  const visible = useMemo(() => sessions
    .filter((item) => (!classId || item.class_id === classId) && (!day || item.session_date === day))
    .sort((a, b) => a.session_date.localeCompare(b.session_date) || a.shift_code.localeCompare(b.shift_code)
      || a.start_time.localeCompare(b.start_time) || a.id.localeCompare(b.id)), [sessions, classId, day]);
  const page = Math.min(requestedPage, Math.max(1, Math.ceil(visible.length / pageSize)));
  const offset = (page - 1) * pageSize;
  const rows = visible.slice(offset, offset + pageSize);
  const upcoming = visible.find((item) => {
    const englishClass = classes.get(item.class_id);
    return englishClass && item.class_status === "ongoing" && item.status === "scheduled" && !item.confirmed_at
      && Date.parse(`${item.session_date}T${item.start_time}+07:00`) > at && !referenceOnly(item, englishClass);
  });

  function changeWeek(date: string) {
    if (!date) return;
    const next = mondayOf(date);
    if (next !== week) { setWeekData(null); setWeek(next); }
    setDay("");
    setPage(1);
  }

  function reload() {
    setRevision((value) => value + 1);
  }

  const unknownClass = classId && !classOptions.has(classId);
  const range = `${formatDate(week)} – ${formatDate(days[6])}`;
  const emptyMessage = classId || day ? "Không có buổi học phù hợp với bộ lọc." : "Không có buổi học trong tuần này.";

  return <section className={`${panelClass} min-w-0 text-pororo-ink`}>
    <div className="flex items-center gap-3">
      <span className="grid size-12 shrink-0 place-items-center rounded-xl bg-pororo-hover text-pororo-active"><NavIcon name="clipboard" className="size-7" /></span>
      <div className="min-w-0"><h2 className="text-2xl font-extrabold sm:text-[28px]">Thời khóa biểu</h2>
        <p className="mt-1 text-sm text-pororo-ink/75">Theo dõi lịch học chính khóa và các buổi học bù của bạn.</p></div>
    </div>
    <div className="grid items-end gap-3 sm:grid-cols-3 2xl:grid-cols-[minmax(10rem,1fr)_minmax(10rem,1fr)_minmax(10rem,1fr)_auto]">
      <label className="block space-y-2 text-sm font-semibold">Tuần bắt đầu
        <Input name="student-timetable-week" type="date" value={week} onChange={(event) => changeWeek(event.target.value)} />
      </label>
      <label className="block space-y-2 text-sm font-semibold">Lớp
        <Select name="student-timetable-class" value={classId} onChange={(event) => { setClassId(event.target.value); setPage(1); }}>
          <option value="">Tất cả lớp</option>
          {unknownClass && <option value={classId}>{loading || !currentClasses ? "Đang kiểm tra lớp…" : currentClasses.error ? "Chưa xác minh được lớp" : "Lớp không khả dụng"}</option>}
          {Array.from(classOptions).sort((a, b) => a[1].localeCompare(b[1], "vi")).map(([id, name]) => <option key={id} value={id}>{name}</option>)}
        </Select>
      </label>
      <label className="block space-y-2 text-sm font-semibold">Ngày
        <Select name="student-timetable-day" value={day} onChange={(event) => { setDay(event.target.value); setPage(1); }}>
          <option value="">Cả tuần</option>
          {days.map((date) => <option key={date} value={date}>{weekdayLabel(date)}, {formatDate(date)}</option>)}
        </Select>
      </label>
      <div className="flex flex-wrap gap-2 sm:col-span-3 2xl:col-span-1">
        <Button variant="secondary" onClick={() => changeWeek(addDays(week, -7))}>Tuần trước</Button>
        <Button variant="secondary" onClick={() => changeWeek(addDays(week, 7))}>Tuần sau</Button>
        <Button variant="secondary" onClick={() => changeWeek(today)}>Tuần này</Button>
        <Button variant="secondary" disabled={loading} onClick={reload}>Tải lại</Button>
      </div>
    </div>
    {currentClasses?.error && !error && <p role="status" className="text-sm text-amber-800">Chưa tải được thông tin lớp đã ghi danh. Bạn có thể tải lại.</p>}
    <div className="flex flex-wrap items-center justify-between gap-3">
      <div role="group" aria-label="Chế độ hiển thị thời khóa biểu" className="flex flex-wrap gap-1 rounded-xl bg-pororo-header p-1">
        <Button variant={mode === "week" ? "primary" : "secondary"} aria-pressed={mode === "week"} onClick={() => setMode("week")}>Lịch tuần</Button>
        <Button variant={mode === "list" ? "primary" : "secondary"} aria-pressed={mode === "list"} onClick={() => setMode("list")}>Danh sách</Button>
      </div>
      <p className="rounded-lg bg-pororo-header px-3 py-2 text-sm font-semibold tabular-nums" aria-live="polite">Tuần {range}</p>
    </div>
    <div aria-busy={loading}>
      {loading ? <p role="status" className="p-4 text-center text-sm">Đang tải lịch học…</p>
        : error ? <div className="flex flex-wrap items-center gap-3 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-800">
          <p role="alert" className="min-w-0 flex-1 wrap-anywhere">{error}</p><Button variant="secondary" onClick={reload}>Thử lại</Button>
        </div> : mode === "week" ? <>
          {!visible.length && <p role="status" className="pb-3 text-sm text-pororo-ink/75">{emptyMessage}</p>}
          <div className="rounded-xl border border-pororo-border">
            <WeeklyScheduleGrid days={days} today={today} items={visible} label="Lịch học trong tuần" caption={`Lịch học tuần ${range}. Chọn một buổi để xem chi tiết.`} showToday compact
              renderSession={(item) => <button key={item.id} type="button" onClick={() => setDetail(item)}
                className={`block w-full space-y-1 rounded-lg border border-pororo-border p-2 text-left hover:border-pororo-active ${focusRing} ${item.status === "cancelled" ? "bg-red-50" : item.makeup_for_session_id ? "bg-blue-50" : "bg-pororo-header"}`}>
                <span className="sr-only">Xem chi tiết buổi học ngày {formatDate(item.session_date)}, {sessionTime(item)}</span>
                <SessionKind item={item} />
                <span className="block wrap-anywhere font-bold">{item.class_name}</span>
                <span className="block wrap-anywhere text-xs">{item.teacher_name || metadataMissing}</span>
                <span className="block wrap-anywhere text-xs font-semibold">Phòng {item.room_name || "chưa xác định"}</span>
                <StudentSessionStatus item={item} at={at} />
                {item.status !== "cancelled" && referenceOnly(item, classes.get(item.class_id)) && <span className="block text-xs font-semibold text-amber-800">Chỉ để tra cứu</span>}
              </button>} />
          </div>
        </> : <div className="overflow-hidden rounded-xl border border-pororo-border [&_nav]:flex-wrap">
          <DataTable caption={`Danh sách buổi học tuần ${range}`} columns={columns}>
            {!rows.length ? <tr><td colSpan={columns.length} className="p-5 text-center text-pororo-ink/75">{emptyMessage}</td></tr>
              : rows.map((item, index) => <tr key={item.id} className={tableStyles.row}>
                <td className={`${tableStyles.indexCell} align-middle tabular-nums`}>{offset + index + 1}</td>
                <td className={cell}><p className="whitespace-nowrap tabular-nums">{formatDate(item.session_date)}</p><p className="whitespace-nowrap text-xs text-pororo-ink/75">{shiftShortLabels[item.shift_code]} · {sessionTime(item)}</p></td>
                <td className={`${cell} wrap-anywhere font-semibold`}>{item.class_name}</td>
                <td className={`${cell} wrap-anywhere`}>{item.teacher_name || metadataMissing}</td>
                <td className={`${cell} wrap-anywhere font-semibold`}>{item.room_name || metadataMissing}</td>
                <td className={cell}><SessionKind item={item} /></td>
                <td className={cell}><StudentSessionStatus item={item} at={at} />
                  {item.status !== "cancelled" && referenceOnly(item, classes.get(item.class_id)) && <p className="mt-1 text-xs font-semibold text-amber-800">Chỉ để tra cứu</p>}
                </td>
                <td className={`${tableStyles.actionCell} align-middle`}><Button variant="secondary" className="whitespace-nowrap"
                  aria-label={`Xem chi tiết lớp ${item.class_name}, ${formatDate(item.session_date)}, ${sessionTime(item)}`} onClick={() => setDetail(item)}>Xem chi tiết</Button></td>
              </tr>)}
          </DataTable>
          <Pagination page={page} pageSize={pageSize} total={visible.length} itemCount={rows.length} ariaLabel="Phân trang thời khóa biểu"
            onPageChange={setPage} onPageSizeChange={(size) => { setPageSize(size); setPage(1); }} />
        </div>}
    </div>
    {!loading && !error && (mode === "week" || upcoming) && <div className={`grid gap-3 ${mode === "week" && upcoming ? "xl:grid-cols-[1fr_1.2fr]" : ""}`}>
      {upcoming && <section className="space-y-2 rounded-xl border border-pororo-border p-4">
        <h3 className="font-bold">Buổi học sắp tới trong tuần đang xem</h3>
        <div className="flex flex-wrap items-center gap-3 rounded-lg bg-pororo-content p-3 text-sm">
          <div className="rounded-lg bg-pororo-hover px-3 py-2 font-bold"><p>{weekdayLabel(upcoming.session_date)}</p><p className="tabular-nums">{formatDate(upcoming.session_date)}</p></div>
          <div className="min-w-0 flex-1 space-y-1"><p className="font-semibold tabular-nums">{sessionTime(upcoming)}</p>
            <p className="wrap-anywhere font-bold">{upcoming.class_name} <SessionKind item={upcoming} /></p>
            <p className="wrap-anywhere">{upcoming.teacher_name || metadataMissing} · Phòng {upcoming.room_name || "chưa xác định"}</p></div>
        </div>
      </section>}
      {mode === "week" && <section className="space-y-2 rounded-xl border border-pororo-border p-4">
        <h3 className="font-bold">Chú thích lịch học</h3>
        <ul className="flex flex-wrap gap-2 text-xs">
          {[...Object.values(sessionKinds), ...Object.entries(sessionStates).map(([state, value]) => state === "taught" ? { ...value, label: "Đã xác nhận" } : value)].map(({ label, tone }) =>
            <li key={label} className={`rounded-full px-2.5 py-1 font-semibold ${tone}`}>{label}</li>)}
        </ul>
        <p className="text-xs text-pororo-ink/75">Chờ xác nhận nghĩa là buổi đã qua giờ kết thúc và chưa được xác nhận giảng dạy.</p>
      </section>}
    </div>}
    {detail && <StudentSessionDetail item={detail} englishClass={classes.get(detail.class_id)} at={at}
      original={sessions.find((item) => item.id === detail.makeup_for_session_id && item.class_id === detail.class_id)}
      onClose={() => setDetail(null)} />}
  </section>;
}
