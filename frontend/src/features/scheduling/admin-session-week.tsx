"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ActionMenu, ActionMenuTrigger } from "@/components/ui/action-menu";
import { Button } from "@/components/ui/button";
import { DataTable, type DataTableColumn } from "@/components/ui/data-table";
import { Input, Select } from "@/components/ui/form-controls";
import { Modal } from "@/components/ui/modal";
import { Pagination } from "@/components/ui/pagination";
import { focusRing, tableStyles } from "@/components/ui/styles";
import { apiRequest } from "@/lib/api/admin-api";
import { AccountAvatar } from "@/features/admin/account-ui";
import { CancelSessionModal, SessionBadge, SessionDetails, canCancelSession, classLabels, sessionState, sessionStates, sessionWarning, vietnamToday, type SessionState } from "./admin-session-ui";
import { MakeupForm } from "./makeup-form";
import { RoomChangeModal, RoomHistoryModal, type RoomChangeSession } from "./room-change-modals";
import { useSessionRoomApi } from "./use-session-room-api";
import {
  addDays, formatDate, mondayOf, shiftLabels, shiftShortLabels, slotStartMs, weekdayLabel,
  type ManagedSession, type SchedulingClass, type ShiftCode, type WeekSession,
} from "./schedule-utils";

type Slot = { date: string; shift: ShiftCode };
type DialogKind = "details" | "change" | "history" | "cancel" | "makeup";
type Dialog = { kind: DialogKind; item: ManagedSession; loading?: boolean; error?: string };
const titles: Record<DialogKind, string> = { details: "Chi tiết buổi học", change: "Đổi phòng buổi học", history: "Lịch sử đổi phòng", cancel: "Hủy buổi học", makeup: "Xếp học bù" };
const shifts: readonly ShiftCode[] = ["evening_1", "evening_2"];
const columns: DataTableColumn[] = [
  { key: "index", label: "STT", className: "w-[5%] text-center whitespace-nowrap" },
  { key: "class", label: "Lớp học", className: "w-[20%] whitespace-nowrap" },
  { key: "teacher", label: "Giáo viên", className: "w-[20%] whitespace-nowrap" },
  { key: "room", label: "Phòng", className: "w-[8%] whitespace-nowrap" },
  { key: "kind", label: "Loại buổi", className: "w-[10%] whitespace-nowrap" },
  { key: "status", label: "Trạng thái", className: "w-[15%] whitespace-nowrap" },
  { key: "actions", label: "Thao tác", className: "w-[22%] text-center whitespace-nowrap" },
];
const consultantColumns: DataTableColumn[] = [
  { key: "index", label: "STT", className: "w-12 text-center" },
  { key: "class", label: "Lớp học" },
  { key: "date", label: "Ngày / Ca", className: "whitespace-nowrap" },
  { key: "teacher", label: "Giáo viên" },
  { key: "room", label: "Phòng học", className: "whitespace-nowrap" },
  { key: "kind", label: "Loại buổi", className: "whitespace-nowrap" },
  { key: "status", label: "Trạng thái", className: "whitespace-nowrap" },
  { key: "actions", label: "Thao tác", className: "w-16 text-center whitespace-nowrap" },
];
const cell = `${tableStyles.cell} align-middle lg:py-2.5`;
const failure = (error: unknown) => error instanceof TypeError ? "Không kết nối được máy chủ. Vui lòng kiểm tra kết nối và thử lại." : error instanceof Error ? error.message : "Không tải được lịch học.";

function CalendarIcon() {
  return <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" className="h-5 w-5 shrink-0"><rect x="3" y="5" width="18" height="16" rx="2" /><path d="M7 3v4m10-4v4M3 11h18M7 15h3" /></svg>;
}
function Chevron({ next = false }: { next?: boolean }) {
  return <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={`h-5 w-5 ${next ? "rotate-180" : ""}`}><path d="m15 5-7 7 7 7" /></svg>;
}

export function AdminSessionWeek({ token }: { token: string }) {
  return <StaffSessionWeek token={token} role="admin" />;
}

/** Full-week data feeds both roles' count grid and paginated details; history loads on demand. */
export function StaffSessionWeek({ token, role, selectedClassId, onClassChange, readOnly = false }: {
  token: string; role: "admin" | "consultant"; selectedClassId?: string;
  onClassChange?: (classId: string) => void; readOnly?: boolean;
}) {
  const [week, setWeek] = useState(() => mondayOf(vietnamToday()));
  const [classes, setClasses] = useState<SchedulingClass[]>([]);
  const [sessions, setSessions] = useState<ManagedSession[]>([]);
  const [localClassId, setClassId] = useState("");
  const classId = selectedClassId ?? localClassId;
  const [className, setClassName] = useState("");
  const [status, setStatus] = useState<SessionState | "">("");
  const [slot, setSlot] = useState<Slot | null>(null);
  const [requestedPage, setPage] = useState(1);
  const [pageClassId, setPageClassId] = useState(classId);
  if (selectedClassId !== undefined && pageClassId !== classId) {
    setPageClassId(classId); setPage(1);
  }
  const [pageSize, setPageSize] = useState(10);
  const [revision, setRevision] = useState(0);
  const [loadedKey, setLoadedKey] = useState("");
  const [weekError, setError] = useState("");
  const [catalogError, setCatalogError] = useState("");
  const [catalogLoadedKey, setCatalogLoadedKey] = useState("");
  const [notice, setNotice] = useState("");
  const [dialog, setDialog] = useState<Dialog | null>(null);
  const [menu, setMenu] = useState<{ item: ManagedSession; anchor: HTMLButtonElement } | null>(null);
  const [at, setAt] = useState(() => Date.now());
  const detailController = useRef<AbortController | null>(null);
  const key = `${token}|${role}|${week}|${revision}`;
  const catalogKey = `${token}|${role}|${revision}`;
  const loading = loadedKey !== key || catalogLoadedKey !== catalogKey;
  const error = weekError || catalogError;
  const closeMenu = useCallback(() => setMenu(null), []);
  const refresh = useCallback(() => { setMenu(null); setRevision((value) => value + 1); }, []);
  const { loadRoomOptions, submitRoomChange, loadHistory } = useSessionRoomApi(token, role);
  const listColumns = role === "consultant" ? consultantColumns : columns;
  const rowCell = role === "consultant" ? "px-3 py-3 align-middle" : cell;
  const detailsId = `${role}-session-details`;
  const actionsId = `${role}-session-actions`;

  useEffect(() => {
    const controller = new AbortController();
    apiRequest<{ items: SchedulingClass[] }>(token, "/scheduling/classes", { signal: controller.signal }).then((data) => {
      if (!controller.signal.aborted) { setClasses(data.items); setCatalogError(""); setCatalogLoadedKey(catalogKey); }
    }).catch((reason: unknown) => {
      if (!controller.signal.aborted) { setCatalogError(failure(reason)); setCatalogLoadedKey(catalogKey); }
    });
    return () => controller.abort();
  }, [token, role, revision, catalogKey]);
  useEffect(() => {
    const controller = new AbortController();
    apiRequest<{ items: ManagedSession[] }>(token, `/scheduling/week?${new URLSearchParams({ week_start: week })}`, { signal: controller.signal }).then((sessionData) => {
      if (controller.signal.aborted) return;
      const rows = [...sessionData.items].sort((a, b) => a.session_date.localeCompare(b.session_date) || a.start_time.localeCompare(b.start_time) || a.id.localeCompare(b.id));
      setSessions(rows); setError(""); setAt(Date.now());
      // Keep an open modal mounted during a 409 reload, preserving its unsaved fields.
      setDialog((current) => {
        const updated = current && !current.loading && rows.find((item) => item.id === current.item.id);
        return updated && current ? { ...current, item: updated } : current;
      });
      setLoadedKey(`${token}|${role}|${week}|${revision}`);
    }).catch((reason: unknown) => {
      if (!controller.signal.aborted) { setError(failure(reason)); setLoadedKey(`${token}|${role}|${week}|${revision}`); }
    });
    return () => controller.abort();
  }, [token, role, week, revision]);
  useEffect(() => {
    const timer = window.setInterval(() => setAt(Date.now()), 30_000);
    return () => window.clearInterval(timer);
  }, []);
  useEffect(() => () => detailController.current?.abort(), []);
  useEffect(() => {
    if (!notice) return;
    const timer = window.setTimeout(() => setNotice(""), 8000);
    return () => window.clearTimeout(timer);
  }, [notice]);

  const { filtered, counts } = useMemo(() => {
    const filtered = sessions.filter((item) => (!classId || item.class_id === classId) && (!status || sessionState(item, at) === status));
    const counts = new Map<string, number>();
    for (const item of filtered) {
      const key = `${item.session_date}|${item.shift_code}`;
      counts.set(key, (counts.get(key) ?? 0) + 1);
    }
    return { filtered, counts };
  }, [sessions, classId, status, at]);
  const details = slot ? filtered.filter((item) => item.session_date === slot.date && item.shift_code === slot.shift) : filtered;
  const page = Math.min(requestedPage, Math.max(1, Math.ceil(details.length / pageSize)));
  const offset = (page - 1) * pageSize;
  const rows = details.slice(offset, offset + pageSize);
  const days = Array.from({ length: 7 }, (_, index) => addDays(week, index));
  const classOptions = new Map(classes.map((item) => [item.id, item.name]));
  if (!loading && !error) sessions.forEach((item) => classOptions.set(item.class_id, item.class_name));
  if (classId && !classOptions.has(classId)) classOptions.set(classId, className || `Mã lớp ${classId}`);

  function changeWeek(value: string) {
    if (!value || dialog) return;
    setWeek(mondayOf(value)); setSlot(null); setPage(1); setMenu(null); setNotice("");
  }
  function closeDialog() { detailController.current?.abort(); setDialog(null); }
  function canChange(item: ManagedSession) {
    return !readOnly && item.room_change_allowed && (role === "admin" || at < slotStartMs(item.session_date, item.shift_code));
  }
  function canCancel(item: ManagedSession) { return !readOnly && canCancelSession(item, at, role); }
  async function open(kind: DialogKind, item: ManagedSession) {
    if ((kind === "change" && !canChange(item)) || (kind === "cancel" && !canCancel(item)) || (kind === "makeup" && !canMakeup(item))) return;
    setMenu(null); detailController.current?.abort();
    const controller = new AbortController(); detailController.current = controller;
    setDialog({ kind, item, loading: true });
    try {
      const current = await apiRequest<ManagedSession>(token, `/class-sessions/${item.id}`, { signal: controller.signal });
      if (controller.signal.aborted) return;
      setDialog({ kind, item: current });
      setSessions((items) => items.map((row) => row.id === current.id ? current : row));
    } catch (reason) { if (!controller.signal.aborted) setDialog({ kind, item, error: failure(reason) }); }
  }
  function roomChanged(updated: RoomChangeSession, previousRoom: string) {
    setSessions((items) => items.map((item) => item.id === updated.id ? { ...item, ...updated } : item));
    setDialog(null); setNotice(`Đã đổi phòng buổi ${formatDate(updated.session_date)} từ ${previousRoom} sang ${updated.room_name}. Các buổi khác giữ nguyên.`); refresh();
  }
  function makeupSaved(created: WeekSession) {
    setDialog(null); setWeek(mondayOf(created.session_date)); setSlot(null); setPage(1);
    setNotice(`Đã xếp học bù ${created.class_name} · ${formatDate(created.session_date)} · ${shiftLabels[created.shift_code]} · Phòng ${created.room_name}. Đang xem tuần có buổi bù với bộ lọc hiện tại.`); refresh();
  }
  function cancellationLabel(item: ManagedSession) {
    return at >= Date.parse(`${item.session_date}T${item.end_time}+07:00`) ? "Hủy ngoại lệ" : at >= slotStartMs(item.session_date, item.shift_code) ? "Hủy khẩn cấp" : "Hủy buổi học";
  }
  const canMakeup = (item: ManagedSession) => !readOnly && item.status === "cancelled" && !item.replacement_session_id && item.class_status === "ongoing";

  return <section className="mx-auto max-w-[1380px] space-y-5 rounded-2xl border border-pororo-border bg-white p-4 text-pororo-ink sm:p-6" aria-busy={loading}>
    <div><h2 className="text-2xl font-extrabold sm:text-[28px]">Lịch học</h2><p className="mt-1 text-sm text-pororo-ink/75">Theo dõi và điều phối các buổi học tại trung tâm.</p></div>
    <div className="flex flex-wrap items-center gap-3">
      <div className="flex min-w-0 flex-wrap items-center gap-2">
        <Button variant="secondary" aria-label="Tuần trước" disabled={Boolean(dialog)} onClick={() => changeWeek(addDays(week, -7))} className="px-3"><Chevron /></Button>
        <div className="relative flex min-h-11 items-center gap-2 rounded-lg border border-pororo-border px-3 text-sm font-semibold focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-pororo-active">
          <CalendarIcon /><span>{formatDate(week)} – {formatDate(addDays(week, 6))}</span>
          <Input type="date" name="schedule-week" aria-label={`Chọn ngày để chuyển tuần, đang xem ${formatDate(week)} đến ${formatDate(addDays(week, 6))}`} value={week} disabled={Boolean(dialog)} className="absolute inset-0 h-full cursor-pointer opacity-0" onChange={(event) => changeWeek(event.target.value)}
            onClick={(event) => event.currentTarget.showPicker?.()} />
        </div>
        <Button variant="secondary" aria-label="Tuần sau" disabled={Boolean(dialog)} onClick={() => changeWeek(addDays(week, 7))} className="px-3"><Chevron next /></Button>
      </div>
      <Button variant="secondary" disabled={Boolean(dialog)} onClick={() => changeWeek(vietnamToday())}>Tuần này</Button>
      {role === "consultant" && <Button variant="secondary" disabled={loading || Boolean(dialog)} onClick={refresh}>Tải lại</Button>}
      <div className="grid w-full gap-3 sm:grid-cols-2 xl:ml-3 xl:w-auto xl:min-w-96 xl:flex-1 xl:border-l xl:border-pororo-border xl:pl-5">
        <Select name="schedule-class" aria-label="Lọc lớp học" value={classId} disabled={Boolean(dialog)} onChange={(event) => { setClassId(event.target.value); onClassChange?.(event.target.value); setClassName(event.target.selectedOptions[0]?.text ?? ""); setPage(1); setMenu(null); }}>
          <option value="">Tất cả lớp</option>{Array.from(classOptions, ([id, name]) => <option key={id} value={id}>{name}</option>)}
        </Select>
        <Select name="schedule-status" aria-label="Lọc trạng thái buổi học" value={status} disabled={Boolean(dialog)} onChange={(event) => { setStatus(event.target.value as SessionState | ""); setPage(1); setMenu(null); }}>
          <option value="">Tất cả trạng thái</option>{Object.entries(sessionStates).map(([value, item]) => <option key={value} value={value}>{item.label}</option>)}
        </Select>
      </div>
    </div>
    {notice && <p role="status" className="rounded-lg bg-pororo-hover p-3 text-sm">{notice}</p>}
    {!loading && error && <div role="alert" className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800"><p>{error}</p><Button variant="secondary" onClick={refresh}>Thử tải lại</Button></div>}
    <section className="overflow-hidden rounded-xl border border-pororo-border" aria-label="Lịch trong tuần">
      <div className="flex flex-wrap items-center justify-between gap-3 bg-pororo-header px-4 py-3">
        <h3 className="flex items-center gap-2 font-bold"><CalendarIcon />Lịch trong tuần</h3>
        <p id="schedule-grid-hint" className="text-xs text-pororo-ink/80">Nhấn vào một ô để xem danh sách các buổi học tương ứng.</p>
      </div>
      <DataTable caption="Số buổi học theo ngày và ca của tuần đang xem" columns={[
        { key: "shift", label: "Ca học", className: "w-36 text-center whitespace-nowrap" },
        ...days.map((date) => ({ key: date, label: <>{weekdayLabel(date)}<span className="mt-0.5 block font-normal">{formatDate(date).slice(0, 5)}</span></>, className: "text-center whitespace-nowrap" })),
      ]}>
        {shifts.map((shift) => <tr key={shift} className="border-t border-pororo-border">
          <th scope="row" className="bg-pororo-content px-3 py-3 text-center font-semibold"><span>{shiftShortLabels[shift]}</span><span className="mt-1 block whitespace-nowrap text-xs font-normal">{shift === "evening_1" ? "18:00–19:45" : "20:00–21:45"}</span></th>
          {days.map((date) => {
            const count = counts.get(`${date}|${shift}`) ?? 0;
            const selected = slot?.date === date && slot.shift === shift;
            return <td key={date} className="px-2 py-2.5"><button type="button" aria-pressed={selected} aria-controls={detailsId} aria-describedby="schedule-grid-hint" aria-label={`${weekdayLabel(date)}, ${formatDate(date)} · ${shiftLabels[shift]} · ${loading || error ? "chưa tải được số buổi" : `${count} buổi`}`} disabled={loading || Boolean(error) || Boolean(dialog)}
              className={`h-11 w-full min-w-20 rounded-lg px-2 text-sm font-bold tabular-nums disabled:opacity-60 ${focusRing} ${selected ? "bg-pororo-active text-white hover:bg-pororo-ink" : count ? "bg-pororo-hover/70 hover:bg-pororo-hover" : "bg-pororo-content text-pororo-ink/70 hover:bg-pororo-hover"}`}
              onClick={() => { setSlot({ date, shift }); setPage(1); setMenu(null); }}>{loading || error ? "—" : `${count} buổi`}</button></td>;
          })}
        </tr>)}
      </DataTable>
    </section>
    <section id={detailsId} className="overflow-hidden rounded-xl border border-pororo-border" aria-label="Danh sách buổi học">
      <div className="flex flex-wrap items-center gap-3 px-4 py-4">
        <h3 className="flex items-center gap-2 font-bold"><CalendarIcon />Danh sách buổi học</h3>
        <p className="rounded-full bg-pororo-header px-3 py-1.5 text-xs font-semibold" aria-live="polite">{slot ? `${weekdayLabel(slot.date)}, ${formatDate(slot.date)} · ${shiftLabels[slot.shift]}` : `Cả tuần ${formatDate(week)} – ${formatDate(addDays(week, 6))}`} · {loading || error ? "—" : details.length} buổi</p>
        {slot && <Button variant="secondary" disabled={Boolean(dialog)} className="sm:ml-auto" onClick={() => { setSlot(null); setPage(1); setMenu(null); }}>Xem cả tuần</Button>}
      </div>
      <p className="px-4 pb-3 text-xs text-pororo-ink/75 sm:hidden">Vuốt ngang để xem đầy đủ thông tin và thao tác.</p>
      <DataTable caption="Chi tiết các buổi học trong phạm vi đang chọn" columns={listColumns}>
        {loading ? <tr><td colSpan={listColumns.length} role="status" className="p-6 text-center">Đang tải lịch học…</td></tr> : error ? <tr><td colSpan={listColumns.length} className="p-6 text-center text-pororo-ink/75">Chưa tải được dữ liệu; hãy thử tải lại.</td></tr> : !rows.length ? <tr><td colSpan={listColumns.length} className="p-6 text-center text-pororo-ink/75">Không có buổi học trong phạm vi và bộ lọc đã chọn.</td></tr> : rows.map((item, index) => {
          const warning = sessionWarning(item, at);
          const initials = item.teacher_name.trim().split(/\s+/u).slice(-2).map((part) => part[0]).join("");
          return <tr key={item.id} className={tableStyles.row}>
            <td className={`${tableStyles.indexCell} align-middle tabular-nums lg:py-2.5`}>{offset + index + 1}</td>
            <td className={rowCell}><p className="min-w-28 break-words font-semibold">{item.class_name}</p><p className="mt-0.5 text-xs text-pororo-ink/75">{classLabels[item.class_status]}</p>{role === "admin" && !slot && <p className="mt-1 whitespace-nowrap text-xs text-pororo-ink/75">{weekdayLabel(item.session_date)}, {formatDate(item.session_date)}<span className="mt-0.5 block">{shiftLabels[item.shift_code]}</span></p>}</td>
            {role === "consultant" && <td className={rowCell}><p className="whitespace-nowrap tabular-nums">{formatDate(item.session_date)}</p><p className="mt-1 whitespace-nowrap text-xs text-pororo-ink/75">{shiftLabels[item.shift_code]}</p></td>}
            <td className={rowCell}><div className={`flex items-center gap-2.5 ${role === "admin" ? "min-w-36" : "min-w-32"}`}>{role === "consultant" ? <AccountAvatar name={item.teacher_name} /> : <span aria-hidden="true" className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-pororo-hover text-xs font-bold">{initials}</span>}<span className="break-words font-medium">{item.teacher_name}</span></div></td>
            <td className={rowCell}><p className="min-w-14 break-words font-semibold">{item.room_name}</p></td>
            <td className={rowCell}><span className={`whitespace-nowrap rounded-full px-2.5 py-1 text-xs font-semibold ${item.makeup_for_session_id ? "bg-purple-100 text-purple-800" : "bg-pororo-hover text-pororo-ink"}`}>{item.makeup_for_session_id ? "Học bù" : "Chính khóa"}</span></td>
            <td className={rowCell}><SessionBadge item={item} at={at} />{warning && <p className="mt-1 max-w-56 text-xs text-pororo-ink/75">{warning}</p>}</td>
            <td className={`${tableStyles.actionCell} align-middle lg:py-2.5`}>
              <div className="flex items-center justify-center gap-2 whitespace-nowrap">
                {role === "admin" && <>{canMakeup(item) ? <Button disabled={Boolean(dialog)} onClick={() => open("makeup", item)}>Xếp học bù</Button> : canChange(item) && <Button variant="secondary" disabled={Boolean(dialog)} onClick={() => open("change", item)}>Đổi phòng</Button>}
                  <Button variant="secondary" disabled={Boolean(dialog)} aria-label={`Lịch sử đổi phòng ${item.class_name}, ${formatDate(item.session_date)}, ${shiftShortLabels[item.shift_code]}`} onClick={() => open("history", item)}>Lịch sử</Button></>}
                <ActionMenuTrigger disabled={Boolean(dialog)} aria-label={`Thao tác buổi ${item.class_name}, ${formatDate(item.session_date)}, ${shiftShortLabels[item.shift_code]}`} aria-expanded={menu?.item.id === item.id} aria-controls={menu?.item.id === item.id ? actionsId : undefined} onClick={(event) => setMenu({ item, anchor: event.currentTarget })} />
              </div>
            </td>
          </tr>;
        })}
      </DataTable>
      <Pagination page={page} pageSize={pageSize} total={loading || error ? 0 : details.length} itemCount={loading || error ? 0 : rows.length} loading={loading} disabled={loading || Boolean(error) || Boolean(dialog)} ariaLabel="Phân trang buổi học"
        onPageChange={(page) => { setPage(page); setMenu(null); }} onPageSizeChange={(limit) => { setPageSize(limit); setPage(1); setMenu(null); }} />
    </section>
    {menu && <ActionMenu id={actionsId} ariaLabel="Thao tác buổi học" anchor={menu.anchor} onClose={closeMenu} items={[
      { id: "details", label: "Xem chi tiết buổi học", onSelect: () => open("details", menu.item) },
      ...(role === "consultant" ? [
        ...(canChange(menu.item) ? [{ id: "change", label: "Đổi phòng", onSelect: () => open("change", menu.item) }] : []),
        { id: "history", label: "Lịch sử đổi phòng", onSelect: () => open("history", menu.item) },
      ] : []),
      ...(canCancel(menu.item) ? [{ id: "cancel", label: cancellationLabel(menu.item), danger: true, onSelect: () => open("cancel", menu.item) }] : []),
      ...(canMakeup(menu.item) ? [{ id: "makeup", label: "Xếp học bù", onSelect: () => open("makeup", menu.item) }] : []),
    ]} />}
    {dialog && (dialog.loading || dialog.error) ? <Modal title={titles[dialog.kind]} onClose={closeDialog} footer={<Button variant="secondary" onClick={closeDialog}>Đóng</Button>}>
      {dialog.loading ? <p role="status">Đang tải buổi học…</p> : <div role="alert" className="space-y-3 text-sm text-red-800"><p>{dialog.error}</p><Button variant="secondary" onClick={() => open(dialog.kind, dialog.item)}>Thử tải lại</Button></div>}
    </Modal> : dialog?.kind === "details" ? <SessionDetails item={dialog.item} at={at} role={role} onClose={closeDialog} />
      : dialog?.kind === "change" ? <RoomChangeModal key={dialog.item.id} session={dialog.item} exception={role === "admin" && at >= slotStartMs(dialog.item.session_date, dialog.item.shift_code)} loadOptions={loadRoomOptions} submit={submitRoomChange} onReload={refresh} onChanged={roomChanged} onClose={closeDialog} />
      : dialog?.kind === "history" ? <RoomHistoryModal key={dialog.item.id} session={dialog.item} loadHistory={loadHistory} onClose={closeDialog} />
      : dialog?.kind === "cancel" ? <CancelSessionModal key={dialog.item.id} token={token} item={dialog.item} at={at} role={role} onClose={closeDialog} onReload={refresh} onSaved={() => { setDialog(null); setNotice("Đã hủy buổi học, giữ lịch sử và chưa tạo buổi học bù."); refresh(); }} />
      : dialog?.kind === "makeup" && (canMakeup(dialog.item) ? <MakeupForm key={dialog.item.id} modal token={token} session={dialog.item} today={vietnamToday(at)} initialDate={week > vietnamToday(at) ? week : vietnamToday(at)} onSaved={makeupSaved} onClose={closeDialog} />
        : <Modal title="Chưa thể xếp học bù" onClose={closeDialog} footer={<Button variant="secondary" onClick={closeDialog}>Đóng</Button>}><p role="alert" className="text-sm">Buổi không còn đủ điều kiện: đã có buổi thay thế, chưa hủy, lớp chưa khai giảng hoặc đã kết thúc. Hãy tải lại lịch để xem dữ liệu mới nhất.</p></Modal>)}
  </section>;
}
