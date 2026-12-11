"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { DataTable, type DataTableColumn } from "@/components/ui/data-table";
import { Input, Select } from "@/components/ui/form-controls";
import { FormField } from "@/components/ui/form-field";
import { ConfirmDialog } from "@/components/ui/modal";
import { tableStyles } from "@/components/ui/styles";
import { ApiError, apiRequest } from "@/lib/api/admin-api";
import { RoomChangeModal, RoomHistoryModal, type RoomChangeSession } from "./room-change-modals";
import { useSessionRoomApi } from "./use-session-room-api";
import {
  addDays, classDays, formatDate, mondayOf, patternLabels, roomReason, teachingPhaseLabel, vietnamToday,
  sessionLabel, shiftLabels, shiftShortLabels, slotStartMs, weekdayLabel, withoutPosition,
  type ManagedSession, type RoomOption, type RoomOptions, type SchedulingClass, type ShiftCode,
} from "./schedule-utils";

type PendingSlot = {
  class_id: string;
  class_name: string;
  teacher_id: string | null;
  session_date: string;
  shift_code: ShiftCode;
  room_id: string;
  room_name: string;
};
type Notice = { tone: "success" | "error"; text: string; retry?: boolean };
type SelectionRequest = { kind: "week" | "class"; value: string };
type AllocationRow = { key: string; date: string; shift: ShiftCode; session?: ManagedSession; draft?: PendingSlot };
type AllocationState = "empty" | "draft" | "saved" | "review" | "cancelled" | "taught";

const errorClass = "rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800";
const successClass = "rounded-lg border border-pororo-border bg-pororo-hover p-3 text-sm";
const hintClass = "text-xs text-pororo-ink/75";

const allocationStates: Record<AllocationState, { label: string; tone: string }> = {
  empty: { label: "Chưa xếp", tone: "bg-slate-100 text-slate-600" },
  draft: { label: "Chưa lưu", tone: "bg-sky-100 text-sky-800" },
  saved: { label: "Đã xếp lịch", tone: "bg-green-100 text-green-800" },
  review: { label: "Cần kiểm tra", tone: "bg-amber-100 text-amber-800" },
  cancelled: { label: "Đã hủy", tone: "bg-red-100 text-red-800" },
  taught: { label: "Đã giảng dạy", tone: "bg-purple-100 text-purple-800" },
};

function AllocationBadge({ state }: { state: AllocationState }) {
  const { label, tone } = allocationStates[state];
  return <span className={`inline-flex whitespace-nowrap rounded-full px-3 py-1 text-xs font-semibold ${tone}`}>{label}</span>;
}

function savedState(session: ManagedSession, at: number): AllocationState {
  if (session.status === "cancelled") return "cancelled";
  if (session.confirmed_at) return "taught";
  if (session.status === "completed" || at >= slotStartMs(session.session_date, session.shift_code)) return "review";
  return "saved";
}

function sessionWarning(session: ManagedSession, at: number): string | null {
  if (session.status === "cancelled" || session.confirmed_at) return null;
  if (session.status === "completed") return "Buổi hoàn thành theo dữ liệu cũ, chưa có xác nhận giảng dạy.";
  if (at >= Date.parse(`${session.session_date}T${session.end_time}+07:00`)) return "Đã qua giờ kết thúc, chưa xác nhận giảng dạy.";
  if (at >= slotStartMs(session.session_date, session.shift_code)) return "Đang trong giờ học, chưa xác nhận giảng dạy.";
  return null;
}

function SessionRoomActions({ session, role, at, disabled, onChange, onHistory }: {
  session: ManagedSession; role: "admin" | "consultant"; at: number; disabled: boolean;
  onChange: (id: string) => void; onHistory: (id: string) => void;
}) {
  const canChange = session.room_change_allowed && (role === "admin" || at < slotStartMs(session.session_date, session.shift_code));
  return <div className="flex flex-wrap gap-2">
    {canChange && <Button variant="secondary" disabled={disabled} onClick={() => onChange(session.id)} aria-label={`Đổi phòng lớp ${session.class_name} ngày ${formatDate(session.session_date)} ${shiftShortLabels[session.shift_code]}`}>Đổi phòng</Button>}
    <Button variant="secondary" disabled={disabled} onClick={() => onHistory(session.id)} aria-label={`Lịch sử đổi phòng lớp ${session.class_name} ngày ${formatDate(session.session_date)} ${shiftShortLabels[session.shift_code]}`}>Lịch sử</Button>
  </div>;
}
const savedColumns: DataTableColumn[] = [
  { key: "date", label: "Ngày / Ca" },
  { key: "class", label: "Lớp" },
  { key: "teacher", label: "Giáo viên" },
  { key: "room", label: "Phòng" },
  { key: "status", label: "Trạng thái" },
  { key: "action", label: "Thao tác", className: "w-56 text-center" },
];

function errorText(error: unknown, fallback: string): string {
  return error instanceof Error ? error.message : fallback;
}

/** Send order must equal display order, because a 409 names the failing item as "Buổi n". */
function comparePending(a: PendingSlot, b: PendingSlot): number {
  return a.session_date.localeCompare(b.session_date) || a.shift_code.localeCompare(b.shift_code) || a.class_name.localeCompare(b.class_name, "vi");
}

function NoticeBox({ notice, onRetry, busy }: { notice: Notice | null; onRetry?: () => void; busy: boolean }) {
  if (!notice) return null;
  if (notice.tone === "success") return <p role="status" className={successClass}>{notice.text}</p>;
  return <div role="alert" className={`${errorClass} flex flex-wrap items-center justify-between gap-3`}>
    <p>{notice.text}</p>
    {notice.retry && onRetry && <Button variant="secondary" disabled={busy} onClick={onRetry}>Thử lại</Button>}
  </div>;
}

export default function WeeklyScheduling({ token, title = "Lập lịch học theo tuần", role = "consultant" }: {
  token: string; title?: string; role?: "admin" | "consultant";
}) {
  const [week, setWeek] = useState(() => mondayOf(vietnamToday()));
  const [refresh, setRefresh] = useState(0);
  const [classes, setClasses] = useState<SchedulingClass[]>([]);
  const [sessions, setSessions] = useState<ManagedSession[]>([]);
  const [changeId, setChangeId] = useState<string | null>(null);
  const [historyId, setHistoryId] = useState<string | null>(null);
  const [roomNotice, setRoomNotice] = useState<Notice | null>(null);
  const [nowMs, setNowMs] = useState(() => Date.now());
  const [dataKey, setDataKey] = useState("");
  const [weekLoadError, setLoadError] = useState("");
  const [classLoadError, setClassLoadError] = useState("");
  const [classDataKey, setClassDataKey] = useState("");
  const [classId, setClassId] = useState("");
  const [options, setOptions] = useState<Record<string, RoomOptions>>({});
  const [optionsKey, setOptionsKey] = useState("");
  const [optionsError, setOptionsError] = useState("");
  const [pending, setPending] = useState<PendingSlot[]>([]);
  const [busy, setBusy] = useState(false);
  const submitting = useRef(false);
  const [formNotice, setFormNotice] = useState<Notice | null>(null);
  const [saveNotice, setSaveNotice] = useState<Notice | null>(null);
  const [failedIndex, setFailedIndex] = useState<number | null>(null);
  const [selectionRequest, setSelectionRequest] = useState<SelectionRequest | null>(null);
  const [centerOpen, setCenterOpen] = useState(false);

  const selected = classes.find((item) => item.id === classId);
  const canPlan = selected?.status === "ongoing" && selected.can_schedule === true;
  const pattern = selected?.study_pattern;
  const shift = selected?.shift_code;
  const currentDataKey = `${token}|${week}|${refresh}`;
  const currentClassDataKey = `${token}|${refresh}`;
  const currentOptionsKey = `${classId}|${week}|${refresh}`;
  const dataLoading = dataKey !== currentDataKey || classDataKey !== currentClassDataKey;
  const loadError = weekLoadError || classLoadError;
  const optionsLoading = canPlan && optionsKey !== currentOptionsKey;
  const roomDialogOpen = Boolean(changeId || historyId);
  const changing = sessions.find((item) => item.id === changeId);
  const history = sessions.find((item) => item.id === historyId);
  const { loadRoomOptions, submitRoomChange, loadHistory } = useSessionRoomApi(token, role);
  const refreshRoomData = useCallback(() => setRefresh((value) => value + 1), []);

  useEffect(() => {
    const timer = window.setInterval(() => setNowMs(Date.now()), 60_000);
    return () => window.clearInterval(timer);
  }, []);

  function roomChanged(updated: RoomChangeSession, previousRoom: string) {
    setSessions((items) => items.map((item) => item.id === updated.id ? { ...item, ...updated } : item));
    setChangeId(null);
    setRoomNotice({ tone: "success", text: `Đã đổi phòng buổi ${formatDate(updated.session_date)} của lớp ${updated.class_name} từ ${previousRoom} sang ${updated.room_name}. Các lựa chọn chưa lưu được giữ nguyên.` });
    refreshRoomData();
  }

  useEffect(() => {
    const controller = new AbortController();
    apiRequest<{ items: SchedulingClass[] }>(token, "/scheduling/classes", { signal: controller.signal }).then((data) => {
      if (!controller.signal.aborted) { setClasses(data.items); setClassLoadError(""); setClassDataKey(currentClassDataKey); }
    }).catch((error: unknown) => {
      if (!controller.signal.aborted) { setClassLoadError(errorText(error, "Không tải được danh mục lớp")); setClassDataKey(currentClassDataKey); }
    });
    return () => controller.abort();
  }, [token, refresh, currentClassDataKey]);
  useEffect(() => {
    const controller = new AbortController();
    const key = `${token}|${week}|${refresh}`;
    apiRequest<{ items: ManagedSession[] }>(token, `/scheduling/week?week_start=${week}`, { signal: controller.signal }).then((weekData) => {
      if (controller.signal.aborted) return;
      setSessions(weekData.items);
      setNowMs(Date.now());
      setLoadError("");
      setDataKey(key);
    }).catch((error: unknown) => {
      if (controller.signal.aborted) return;
      setLoadError(errorText(error, "Không tải được dữ liệu lập lịch"));
      setDataKey(key);
    });
    return () => controller.abort();
  }, [token, week, refresh]);

  // Ask the Backend about every class day of the week; it decides which day, shift and room can be used.
  useEffect(() => {
    if (!canPlan || !classId || !pattern || !shift) return;
    const controller = new AbortController();
    const key = `${classId}|${week}|${refresh}`;
    const days = classDays(week, pattern);
    Promise.all(days.map((date) => apiRequest<RoomOptions>(token, `/scheduling/room-options?${new URLSearchParams({
      class_id: classId, session_date: date, shift_code: shift, purpose: "regular",
    })}`, { signal: controller.signal }))).then((results) => {
      if (controller.signal.aborted) return;
      setOptions(Object.fromEntries(days.map((date, index) => [date, results[index]])));
      setOptionsError("");
      setOptionsKey(key);
    }).catch((error: unknown) => {
      if (controller.signal.aborted) return;
      setOptions({});
      setOptionsError(errorText(error, "Không tải được tình trạng phòng"));
      setOptionsKey(key);
    });
    return () => controller.abort();
  }, [token, classId, week, refresh, pattern, shift, canPlan]);

  const pendingForClass = selected ? pending.filter((item) => item.class_id === selected.id).length : 0;
  const remaining = selected?.available_to_schedule == null ? null : selected.available_to_schedule - pendingForClass;

  /** Unsaved items are unknown to the Backend, so their class, teacher and room clashes are shown here. */
  function dayIssue(date: string): string | null {
    if (!selected) return null;
    if (selected.status !== "ongoing") return "Cần Admin khai giảng lớp trước khi tạo lịch mới.";
    if (!selected.start_date || !selected.end_date) return "Chưa đủ ngày bắt đầu và kết thúc của lớp.";
    if (date < selected.start_date) return `Chỉ được lập lịch từ ngày ${formatDate(selected.start_date)}.`;
    if (date > selected.end_date) return "Ngày học nằm sau ngày kết thúc dự kiến của lớp.";
    if (!canPlan) return "Lớp chưa đủ điều kiện hoặc đã hết chỉ tiêu để lập lịch mới. Hãy kiểm tra lại phân công và tiến độ.";
    const option = options[date];
    if (!option) return "Chưa có thông tin";
    if (!option.slot_valid) return withoutPosition(option.slot_detail ?? "Không thể xếp ngày này");
    const teacherClash = selected.teacher_id ? pending.find((item) => item.class_id !== selected.id && item.session_date === date && item.shift_code === selected.shift_code && item.teacher_id === selected.teacher_id) : undefined;
    if (teacherClash) return `Giáo viên đã có buổi lớp ${teacherClash.class_name} trong danh sách chuẩn bị`;
    return null;
  }

  function roomChoices(date: string): RoomOption[] {
    if (!selected || !date) return [];
    return (options[date]?.items ?? []).map((item): RoomOption => {
      const taken = pending.find((row) => row.class_id !== selected.id && row.session_date === date && row.shift_code === selected.shift_code && row.room_id === item.room_id);
      return taken && item.available
        ? { ...item, available: false, reason_code: "ROOM_OCCUPIED", detail: `Đã chọn cho lớp ${taken.class_name} trong danh sách chuẩn bị` }
        : item;
    });
  }

  function applySelection(request: SelectionRequest) {
    if (request.kind === "week") setWeek(request.value);
    else setClassId(request.value);
    setPending([]);
    setFailedIndex(null);
    setFormNotice(null);
    setSaveNotice(null);
    setRoomNotice(null);
    setSelectionRequest(null);
  }

  function requestWeek(value: string) {
    if (!value || busy || roomDialogOpen) return;
    const next = mondayOf(value);
    if (next === week) return;
    const request: SelectionRequest = { kind: "week", value: next };
    if (pending.length) setSelectionRequest(request);
    else applySelection(request);
  }

  function changeClass(value: string) {
    if (value === classId || busy || roomDialogOpen) return;
    const request: SelectionRequest = { kind: "class", value };
    if (pending.length) setSelectionRequest(request);
    else applySelection(request);
  }

  function selectRoom(date: string, roomId: string) {
    if (!selected || busy) return;
    const existing = pending.find((item) => item.class_id === selected.id && item.session_date === date);
    if (roomId) {
      const choice = roomChoices(date).find((item) => item.room_id === roomId);
      const issue = dayIssue(date);
      if (issue || !choice?.available) {
        setFormNotice({ tone: "error", text: issue ?? (choice ? roomReason(choice) : "Chọn phòng hợp lệ.") });
        return;
      }
      if (!existing && (remaining === null || remaining <= 0)) {
        setFormNotice({ tone: "error", text: "Lớp chưa cấu hình hoặc đã đủ số buổi có thể xếp." });
        return;
      }
      setPending((items) => [...items.filter((item) => item.class_id !== selected.id || item.session_date !== date), {
        class_id: selected.id, class_name: selected.name, teacher_id: selected.teacher_id,
        session_date: date, shift_code: selected.shift_code, room_id: choice.room_id, room_name: choice.room_name,
      }].sort(comparePending));
    } else {
      setPending((items) => items.filter((item) => item.class_id !== selected.id || item.session_date !== date));
    }
    setFailedIndex(null);
    setFormNotice(null);
    setSaveNotice(null);
  }

  async function save() {
    if (!canSave || submitting.current) return;
    submitting.current = true;
    setBusy(true);
    setFormNotice(null);
    setSaveNotice(null);
    setFailedIndex(null);
    try {
      const result = await apiRequest<{ created: number }>(token, "/scheduling/week", {
        method: "POST",
        body: JSON.stringify({ week_start: week, items: pending.map(({ class_id, session_date, shift_code, room_id }) => ({ class_id, session_date, shift_code, room_id })) }),
      });
      setPending([]);
      setSaveNotice({ tone: "success", text: `Đã lưu ${result.created} buổi học. Phòng thực tế của từng buổi đã được giữ.` });
    } catch (error) {
      if (error instanceof ApiError && error.status === 409) {
        const position = /^Buổi (\d+):/.exec(error.message);
        if (position) setFailedIndex(Number(position[1]) - 1);
        setSaveNotice({ tone: "error", text: `${error.message}. Chưa buổi nào trong đợt được lưu; hãy bỏ hoặc thay buổi bị lỗi rồi lưu lại.` });
      } else if (error instanceof ApiError && error.status === 503) {
        setSaveNotice({ tone: "error", text: `${error.message}. Danh sách chuẩn bị vẫn được giữ nguyên.`, retry: true });
      } else {
        setSaveNotice({ tone: "error", text: errorText(error, "Không lưu được lịch tuần") });
      }
    } finally {
      submitting.current = false;
      setBusy(false);
      setRefresh((value) => value + 1);
    }
  }

  const weekEnd = addDays(week, 6);
  const weekSessions = sessions.filter((item) => item.session_date >= week && item.session_date <= weekEnd);
  const classSessions = weekSessions.filter((item) => item.class_id === classId);
  const patternDates = selected ? classDays(week, selected.study_pattern) : [];
  const startDate = selected?.start_date;
  const endDate = selected?.end_date;
  const validDates = startDate && endDate ? patternDates.filter((date) => date >= startDate && date <= endDate) : [];
  const slotDates = patternDates;
  const allocatedDays = validDates.filter((date) => classSessions.some((item) => (
    item.session_date === date && item.shift_code === selected?.shift_code && item.status !== "cancelled"
  ))).length;
  const allocationPercent = validDates.length ? Math.round(allocatedDays / validDates.length * 100) : 0;
  const optionsReady = canPlan && !optionsLoading && !optionsError;
  const roomInfo = new Map((optionsReady ? Object.values(options).flatMap((value) => value.items) : []).map((item) => [item.room_id, item]));

  function pendingIssue(item: PendingSlot): string | null {
    if (!selected || item.class_id !== selected.id) return "Lớp đã thay đổi; hãy chọn lại lớp để kiểm tra.";
    if (item.shift_code !== selected.shift_code) return "Ca học đã thay đổi; hãy bỏ chọn rồi chọn lại phòng.";
    if (!optionsReady) return null;
    const issue = dayIssue(item.session_date);
    if (issue) return issue;
    const choice = roomChoices(item.session_date).find((room) => room.room_id === item.room_id);
    return !choice ? "Phòng đã chọn không còn trong danh sách khả dụng."
      : !choice.available ? roomReason(choice) : null;
  }

  const pendingIssues = new Map(pending.map((item) => [item.session_date, pendingIssue(item)]));
  const canSave = canPlan && pending.length > 0 && !busy && !roomDialogOpen && !dataLoading && !loadError
    && optionsReady && remaining !== null && remaining >= 0 && !pending.some((item) => pendingIssues.get(item.session_date));
  const rows: AllocationRow[] = classSessions.map((session) => ({
    key: session.id, date: session.session_date, shift: session.shift_code, session,
  }));
  if (selected) {
    // Keep every saved history row; only empty regular slots receive a room picker.
    const dates = new Set([...slotDates, ...pending.filter((item) => item.class_id === classId).map((item) => item.session_date)]);
    for (const date of dates) {
      const draft = pending.find((item) => item.class_id === classId && item.session_date === date);
      const saved = classSessions.filter((item) => item.session_date === date && item.shift_code === selected.shift_code);
      const live = saved.some((item) => item.status !== "cancelled");
      if (draft || (!live && (!saved.length || (optionsReady && options[date]?.slot_valid)))) {
        rows.push({ key: `new-${date}`, date, shift: selected.shift_code, draft });
      }
    }
  }
  rows.sort((a, b) => a.date.localeCompare(b.date) || a.shift.localeCompare(b.shift) || a.key.localeCompare(b.key));
  const failedSlot = failedIndex === null ? undefined : pending[failedIndex];
  const initialLoading = dataLoading && !classes.length && !loadError;
  const interactionsDisabled = busy || roomDialogOpen || dataLoading || Boolean(loadError);
  const centerCount = weekSessions.filter((item) => item.status !== "cancelled").length;

  return <section className="space-y-5 text-pororo-ink" aria-busy={dataLoading || optionsLoading || busy} aria-label={title}>
    <div>
      <h2 className="text-2xl font-extrabold sm:text-[28px]">{title}</h2>
      <p className="mt-2 text-sm text-pororo-ink/75">Chọn lớp, tuần học và phân bổ phòng cho từng buổi trong tuần.</p>
    </div>

    <section aria-label="Chọn lớp và tuần học" className="grid gap-5 rounded-2xl border border-pororo-border bg-white p-4 sm:p-5 xl:grid-cols-[minmax(0,1fr)_minmax(0,1.8fr)]">
      <FormField id="ws-class" label="Lớp học">
        <Select id="ws-class" value={classId} disabled={initialLoading || busy || roomDialogOpen} onChange={(event) => changeClass(event.target.value)}>
          <option value="">{initialLoading ? "Đang tải lớp…" : "Chọn lớp học"}</option>
          {selected && !canPlan && <option value={selected.id} disabled>{selected.name} · Không được tạo lịch mới</option>}
          {classes.filter((item) => item.status === "ongoing" && item.can_schedule).map((item) => <option key={item.id} value={item.id}>{item.name} · {teachingPhaseLabel(item, vietnamToday(nowMs))}</option>)}
        </Select>
        <p className={hintClass}>Chỉ chọn lớp đã khai giảng, có giáo viên hợp lệ, đủ khoảng ngày và còn chỉ tiêu lập lịch.</p>
        {!dataLoading && !loadError && !classes.some((item) => item.status === "ongoing" && item.can_schedule) && <p role="status" className={hintClass}>Chưa có lớp đủ điều kiện lập lịch. Cần kiểm tra khai giảng, phân công giáo viên và chỉ tiêu số buổi.</p>}
      </FormField>
      <div className="space-y-2 xl:border-l xl:border-pororo-border xl:pl-5">
        <p className="text-sm font-semibold">Tuần học</p>
        <div className="flex flex-wrap items-center gap-2">
          <Button variant="secondary" disabled={busy || roomDialogOpen} aria-label="Tuần trước" onClick={() => requestWeek(addDays(week, -7))}><svg aria-hidden="true" viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="m14 6-6 6 6 6" /></svg></Button>
          <p className="rounded-lg border border-pororo-border bg-pororo-header px-3 py-2.5 text-sm font-bold tabular-nums" aria-live="polite">{formatDate(week)} – {formatDate(weekEnd)}</p>
          <Button variant="secondary" disabled={busy || roomDialogOpen} aria-label="Tuần sau" onClick={() => requestWeek(addDays(week, 7))}><svg aria-hidden="true" viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="m10 6 6 6-6 6" /></svg></Button>
          <Button variant="secondary" disabled={busy || roomDialogOpen} onClick={() => requestWeek(vietnamToday())}>Tuần này</Button>
          <label className="min-w-0 text-sm">
            <span className="sr-only">Chọn ngày để chuyển nhanh đến tuần học</span>
            <Input type="date" lang="vi" value={week} disabled={busy || roomDialogOpen} onChange={(event) => requestWeek(event.target.value)} className="w-auto!" />
          </label>
        </div>
      </div>
    </section>

    {dataLoading && <p role="status" className="text-sm">Đang cập nhật lịch và thông tin lớp…</p>}
    {!dataLoading && loadError && <div role="alert" className={`${errorClass} flex flex-wrap items-center justify-between gap-3`}><p>{loadError}</p><Button variant="secondary" disabled={busy} onClick={refreshRoomData}>Tải lại</Button></div>}
    {!selected && !initialLoading && <p className="rounded-2xl border border-dashed border-pororo-border bg-white p-6 text-center text-sm">{classId ? "Lớp không còn trong danh sách điều phối. Chọn lại lớp học hoặc tải lại dữ liệu." : "Chọn lớp học để bắt đầu phân bổ phòng"}</p>}
    {!selected && <NoticeBox notice={saveNotice} busy={busy} />}

    {selected && <>
      <section aria-label="Thông tin lớp học" className="space-y-4 rounded-2xl border border-pororo-border bg-pororo-header p-4 sm:p-5">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <div><h3 className="break-words text-xl font-extrabold">{selected.name}</h3><span className={`mt-1 inline-flex rounded-full px-3 py-1 text-xs font-semibold ${selected.status === "pending" ? "bg-amber-100 text-amber-800" : "bg-green-100 text-green-800"}`}>{teachingPhaseLabel(selected, vietnamToday(nowMs))}</span></div>
          {[
            ["Giáo viên phụ trách", selected.teacher_name ?? "Chưa phân công"],
            ["Lịch học cố định", patternLabels[selected.study_pattern]],
            ["Ca học", shiftLabels[selected.shift_code]],
            ["Sĩ số", `${selected.active_students}/${selected.max_students} học viên`],
          ].map(([label, value]) => <dl key={label}><dt className={hintClass}>{label}</dt><dd className="mt-1 break-words text-sm font-semibold">{value}</dd></dl>)}
        </div>
        <div className="flex flex-wrap gap-x-5 gap-y-2 border-t border-pororo-border pt-3 text-xs">
          <p>Bắt đầu giảng dạy: <strong>{selected.status === "pending" ? "Chưa xác định" : startDate ? formatDate(startDate) : "Chưa có dữ liệu"}</strong></p>
          <p>Kết thúc dự kiến: <strong>{endDate ? formatDate(endDate) : "Chưa có dữ liệu"}</strong></p>
          <p>Tối thiểu <strong>{selected.min_students} học viên</strong></p>
          <p>Phòng cần ít nhất <strong>{selected.max_students} chỗ</strong></p>
        </div>
        <dl className="grid grid-cols-2 gap-3 text-sm lg:grid-cols-4">
          {[
            ["Tổng số buổi", selected.total_sessions ?? "Chưa cấu hình"],
            ["Đã xác nhận giảng dạy", selected.completed_sessions],
            ["Đã xếp lịch", selected.scheduled_sessions],
            ["Còn có thể xếp", remaining === null ? "Chưa xác định" : `${remaining}${pendingForClass ? ` (đã trừ ${pendingForClass} buổi chưa lưu)` : ""}`],
          ].map(([label, value]) => <div key={label}><dt className={hintClass}>{label}</dt><dd className="mt-0.5 font-bold tabular-nums">{value}</dd></div>)}
        </dl>
        {selected.status === "pending" ? <p role="status" className="text-xs text-amber-900">Cần Admin khai giảng trước khi lập lịch hoặc học bù mới. Lịch cũ được giữ nguyên để tra cứu và xử lý.</p>
          : startDate && <p role="status" className="text-sm">Lớp {selected.name} bắt đầu giảng dạy từ ngày {formatDate(startDate)}. Chỉ được lập lịch từ ngày này trở đi.</p>}
        {selected.completed_sessions === 0 && selected.scheduled_sessions === 0 && selected.unconfirmed_sessions === 0 && <p className={hintClass}>Chưa có buổi đang lên lịch hoặc đã giảng dạy. Hãy bố trí buổi đầu tiên; hệ thống không tự dời ngày bắt đầu hoặc tạo lịch quá khứ.</p>}
        {startDate && validDates.length === 0 && week < mondayOf(startDate) && <Button variant="secondary" disabled={busy || roomDialogOpen} onClick={() => requestWeek(startDate)}>Đến tuần bắt đầu giảng dạy</Button>}
      </section>

      <section aria-label="Phân bổ phòng từng buổi" className="space-y-4 rounded-2xl border border-pororo-border bg-white p-4 sm:p-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div><h3 className="text-xl font-extrabold">Phân bổ phòng trong tuần</h3><p className={`mt-1 ${hintClass}`}>Chọn phòng cho những buổi cần lưu; có thể bổ sung các buổi còn lại sau.</p></div>
          <div className="w-full space-y-1.5 sm:w-72" aria-live="polite">
            <p className="text-sm">Đã phân bổ: <strong>{startDate && endDate ? `${allocatedDays}/${validDates.length} buổi` : "Chưa xác định"}</strong></p>
            <div role="progressbar" aria-label="Tiến độ phân bổ các ngày chính khóa trong tuần" aria-valuemin={0} aria-valuemax={100} aria-valuenow={allocationPercent}
              aria-valuetext={startDate && endDate ? `${allocatedDays}/${validDates.length} ngày chính khóa đã có lịch chưa hủy` : "Chưa đủ khoảng ngày của lớp để tính tiến độ"}
              className="h-2 overflow-hidden rounded-full bg-pororo-hover"><div className="h-full rounded-full bg-pororo-active" style={{ width: `${allocationPercent}%` }} /></div>
            {!startDate || !endDate ? <p className={hintClass}>Chưa đủ khoảng ngày để xác định chỉ tiêu tuần.</p> : validDates.length === 0 && <p className={hintClass}>Tuần này không có ngày chính khóa trong thời gian lớp.</p>}
          </div>
        </div>
        {optionsLoading && <p role="status" className="text-sm">Đang kiểm tra phòng theo ngày và ca…</p>}
        {!optionsLoading && optionsError && <div role="alert" className={`${errorClass} flex flex-wrap items-center justify-between gap-3`}><p>{optionsError}</p><Button variant="secondary" disabled={busy} onClick={refreshRoomData}>Thử lại</Button></div>}
        <NoticeBox notice={formNotice} busy={busy} />
        <NoticeBox notice={roomNotice} busy={busy} />

        <div className="lg:overflow-x-auto">
          <table role="table" aria-label="Phân bổ phòng của lớp trong tuần" className="block w-full border-collapse text-left text-sm lg:table lg:min-w-[840px]">
            <thead role="rowgroup" className="sr-only bg-pororo-header lg:not-sr-only lg:table-header-group"><tr role="row">
              {["Ngày học", "Ca học", "Phòng học", "Trạng thái", "Thao tác"].map((label) => <th key={label} role="columnheader" scope="col" className="whitespace-nowrap px-4 py-3 font-bold">{label}</th>)}
            </tr></thead>
            <tbody role="rowgroup" className="grid gap-3 lg:table-row-group">
              {rows.map((row) => {
                const { session, draft } = row;
                const choices = optionsReady ? roomChoices(row.date) : [];
                const freeRooms = choices.filter((item) => item.available);
                const blockedRooms = choices.filter((item) => !item.available);
                const chosen = choices.find((item) => item.room_id === draft?.room_id);
                const warning = session ? sessionWarning(session, nowMs) : null;
                const issue = session ? null : draft ? pendingIssues.get(row.date) : dayIssue(row.date);
                const failed = Boolean(draft && failedSlot?.class_id === draft.class_id && failedSlot.session_date === draft.session_date);
                const state = session ? savedState(session, nowMs) : failed || issue ? "review" : draft ? "draft" : "empty";
                const capacity = session ? roomInfo.get(session.room_id)?.capacity : chosen?.capacity;
                const limitReached = !draft && (remaining === null || remaining <= 0);
                const fieldId = `ws-room-${row.date}`;
                return <tr role="row" key={row.key} className={`grid grid-cols-2 gap-3 rounded-xl border p-4 lg:table-row lg:rounded-none lg:border-x-0 lg:border-b-0 lg:p-0 ${failed ? "border-red-200 bg-red-50" : "border-pororo-border even:bg-pororo-content/50 hover:bg-pororo-hover/40"}`}>
                  <td role="cell" className="align-middle lg:px-4 lg:py-3"><p className={hintClass}>{weekdayLabel(row.date)}</p><p className="font-bold tabular-nums">{formatDate(row.date)}</p>{session?.makeup_for_session_id && <p className={hintClass}>Học bù</p>}</td>
                  <td role="cell" className="align-middle lg:px-4 lg:py-3"><p className="mb-1 text-xs text-pororo-ink/75 lg:hidden">Ca học</p><p>{session ? `${session.start_time.slice(0, 5)}–${session.end_time.slice(0, 5)}` : shiftLabels[row.shift]}</p></td>
                  <td role="cell" className="col-span-2 align-middle lg:px-4 lg:py-3">
                    {session ? <><p className="font-semibold">{session.room_name}</p><p className={hintClass}>{capacity !== undefined ? `${capacity} chỗ` : optionsLoading ? "Đang cập nhật sức chứa…" : "Chưa có dữ liệu sức chứa"}</p></> : <>
                      <label htmlFor={fieldId} className="mb-1 block text-xs text-pororo-ink/75 lg:sr-only">Phòng học ngày {formatDate(row.date)}</label>
                      <Select id={fieldId} value={draft?.room_id ?? ""} disabled={interactionsDisabled || optionsLoading || !optionsReady || Boolean(dayIssue(row.date)) || limitReached}
                        className="min-w-0 lg:w-64!" aria-invalid={Boolean(draft && issue)} aria-describedby={`${fieldId}-hint`} onChange={(event) => selectRoom(row.date, event.target.value)}>
                        <option value="">Chọn phòng…</option>
                        {draft && (!chosen || !chosen.available) && <option value={draft.room_id} disabled>{draft.room_name}{chosen ? ` · ${chosen.capacity} chỗ` : ""} — {chosen ? roomReason(chosen) : "Không còn trong danh sách khả dụng"}</option>}
                        {freeRooms.length > 0 && <optgroup label="Có thể chọn">{freeRooms.map((item) => <option key={item.room_id} value={item.room_id}>{item.room_name} · {item.capacity} chỗ — Còn trống</option>)}</optgroup>}
                        {blockedRooms.length > 0 && <optgroup label="Không thể chọn">{blockedRooms.filter((item) => item.room_id !== draft?.room_id).map((item) => <option key={item.room_id} value={item.room_id} disabled>{item.room_name} · {item.capacity} chỗ — {roomReason(item)}</option>)}</optgroup>}
                      </Select>
                      <p id={`${fieldId}-hint`} className={`mt-1 ${issue ? "text-xs text-red-800" : hintClass}`}>{issue ?? (capacity !== undefined ? `${capacity} chỗ` : optionsReady ? `${freeRooms.length} phòng có thể chọn` : "Chờ thông tin phòng khả dụng")}</p>
                      {limitReached && !issue && <p className={hintClass}>Chưa cấu hình hoặc đã đủ số buổi có thể xếp.</p>}
                    </>}
                  </td>
                  <td role="cell" className="col-span-2 align-middle lg:px-4 lg:py-3"><AllocationBadge state={state} />
                    {draft && state === "review" && <p className={`mt-1 ${hintClass}`}>Lựa chọn chưa lưu</p>}
                    {failed && <p className="mt-1 text-xs text-red-800">Buổi này bị từ chối khi lưu.</p>}
                    {warning && <p className="mt-1 max-w-56 text-xs text-amber-900">{warning}</p>}
                    {session?.status === "cancelled" && session.cancellation_reason && <p className={`mt-1 max-w-56 break-words ${hintClass}`}>{session.cancellation_reason}</p>}
                  </td>
                  <td role="cell" className="col-span-2 align-middle lg:px-4 lg:py-3">
                    {session ? <SessionRoomActions session={session} role={role} at={nowMs} disabled={interactionsDisabled} onChange={setChangeId} onHistory={setHistoryId} />
                      : draft ? <Button variant="secondary" disabled={busy} onClick={() => selectRoom(row.date, "")}>Bỏ chọn</Button> : <span className="text-pororo-ink/50">—</span>}
                  </td>
                </tr>;
              })}
              {rows.length === 0 && <tr role="row"><td role="cell" colSpan={5} className="block py-6 text-sm text-pororo-ink/75 lg:table-cell">Không có ngày học thuộc thời gian lớp hoặc buổi đã lưu trong tuần này. Chọn tuần khác để phân bổ.</td></tr>}
            </tbody>
          </table>
        </div>

        {remaining !== null && remaining < 0 && <p role="alert" className={errorClass}>Các lựa chọn vượt chỉ tiêu còn lại. Bỏ ít nhất {-remaining} buổi trước khi lưu.</p>}
        <NoticeBox notice={saveNotice} busy={busy} onRetry={canSave ? save : undefined} />
        <div className="flex flex-wrap items-center justify-between gap-4 border-t border-pororo-border pt-4">
          <div><p className="text-sm font-semibold" role="status">Có {pending.length} buổi mới cần lưu</p><p className={`mt-1 ${hintClass}`}>Hệ thống kiểm tra lại sức chứa và xung đột khi lưu toàn bộ lựa chọn.</p></div>
          <Button disabled={!canSave} onClick={save}>{busy ? "Đang lưu…" : "Lưu phân bổ"}</Button>
        </div>
      </section>
    </>}

    <section aria-label="Lịch toàn trung tâm trong tuần" className="overflow-hidden rounded-2xl border border-pororo-border bg-white">
      <div className="flex flex-wrap items-center justify-between gap-3 p-4 sm:p-5">
        <div><h3 className="font-bold">Lịch toàn trung tâm trong tuần</h3><p className={`mt-1 ${hintClass}`}>{dataLoading ? "Đang cập nhật lịch…" : `${centerCount} buổi đã xếp lịch`}</p></div>
        <Button variant="secondary" aria-expanded={centerOpen} aria-controls="ws-center-calendar" onClick={() => setCenterOpen((value) => !value)}>{centerOpen ? "Thu gọn" : "Mở rộng"}</Button>
      </div>
      <div id="ws-center-calendar" hidden={!centerOpen}>
        <DataTable caption="Lịch toàn trung tâm trong tuần" columns={savedColumns}>
          {weekSessions.map((item) => <tr key={item.id} className={tableStyles.row}>
            <td className={tableStyles.cell}>{weekdayLabel(item.session_date)} · {formatDate(item.session_date)}<span className={`block ${hintClass}`}>{shiftLabels[item.shift_code]}</span></td>
            <td className={tableStyles.cell}><span className="font-semibold">{item.class_name}</span>{item.makeup_for_session_id && <span className={`block ${hintClass}`}>Học bù</span>}</td>
            <td className={tableStyles.cell}>{item.teacher_name}</td>
            <td className={tableStyles.cell}>{item.room_name}</td>
            <td className={tableStyles.cell}><AllocationBadge state={savedState(item, nowMs)} /><p className={`mt-1 ${hintClass}`}>{sessionLabel(item)}</p></td>
            <td className={tableStyles.cell}><SessionRoomActions session={item} role={role} at={nowMs} disabled={interactionsDisabled} onChange={setChangeId} onHistory={setHistoryId} /></td>
          </tr>)}
          {weekSessions.length === 0 && <tr><td colSpan={savedColumns.length} className={tableStyles.cell}>{dataLoading ? "Đang tải lịch tuần…" : loadError ? "Chưa tải được lịch. Hãy thử lại." : "Chưa có buổi học trong tuần này."}</td></tr>}
        </DataTable>
      </div>
    </section>

    {changing && <RoomChangeModal key={changing.id} session={changing} exception={role === "admin" && nowMs >= slotStartMs(changing.session_date, changing.shift_code)}
      loadOptions={loadRoomOptions} submit={submitRoomChange} onReload={refreshRoomData} onChanged={roomChanged} onClose={() => setChangeId(null)} />}
    {history && <RoomHistoryModal key={history.id} session={history} loadHistory={loadHistory} onClose={() => setHistoryId(null)} />}
    {selectionRequest && <ConfirmDialog title="Bỏ các lựa chọn chưa lưu?" size="compact" cancelLabel="Ở lại" confirmLabel={selectionRequest.kind === "week" ? "Đổi tuần" : "Đổi lớp"}
      onClose={() => setSelectionRequest(null)} onConfirm={() => applySelection(selectionRequest)}>
      <p className="text-sm">Có {pending.length} buổi chưa lưu. {selectionRequest.kind === "week" ? `Chuyển sang tuần ${formatDate(selectionRequest.value)}` : "Chuyển lớp"} sẽ bỏ các lựa chọn này; lịch đã lưu không bị ảnh hưởng. Chọn Ở lại để lưu phân bổ trước.</p>
    </ConfirmDialog>}
  </section>;
}
