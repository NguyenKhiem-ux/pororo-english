"use client";

import { useEffect, useId, useRef, useState, type Dispatch, type SetStateAction } from "react";
import { ActionMenu, ActionMenuTrigger } from "@/components/ui/action-menu";
import { Button } from "@/components/ui/button";
import { DataTable, type DataTableColumn } from "@/components/ui/data-table";
import { Input, Select } from "@/components/ui/form-controls";
import { Pagination } from "@/components/ui/pagination";
import { focusRing, tableStyles } from "@/components/ui/styles";
import { AccountAvatar, dateLabel } from "@/features/admin/account-ui";
import type { CourseOption } from "@/features/admin/class-ui";
import { formatDateTime, patternLabels, shiftLabels, type StudyPattern, type ShiftCode } from "@/features/scheduling/schedule-utils";
import { apiRequest } from "@/lib/api/admin-api";
import { RegistrationRequestDialog, RequestStatusBadge, registrationError } from "./registration-request-dialog";
import { DemandAssignmentDialog } from "./demand-assignment-dialog";
import { DemandActionDialog, type DemandAction } from "./demand-action-dialog";
import type { RegistrationClassOption, RegistrationRequest } from "./registration-types";

export type RequestView = { q: string; classId: string; courseId: string; pattern: StudyPattern | ""; shift: ShiftCode | ""; status: "" | "pending" | "approved" | "rejected" | "cancelled"; page: number; limit: number };
type DemandGroup = { course_id: string; course_name: string; study_pattern: StudyPattern; shift_code: ShiftCode; waiting_students: number; default_min_students: number | null; minimum_reached: boolean | null; oldest_registration_at: string };
type Summary = { groups: DemandGroup[]; courses: CourseOption[]; total_waiting_students: number; total_groups: number; groups_at_minimum: number };
const columns: DataTableColumn[] = [
  { key: "selection", label: "Chọn", className: "w-12" }, { key: "index", label: "STT", className: "w-12 text-center" },
  { key: "student", label: "Học viên" }, { key: "course", label: "Khóa học" },
  { key: "preferences", label: "Lịch – Ca mong muốn" }, { key: "date", label: "Ngày đăng ký" },
  { key: "status", label: "Trạng thái" }, { key: "actions", label: "Thao tác", className: "text-center" },
];
const cell = `${tableStyles.cell} align-middle lg:py-3`;
const waiting = (r: RegistrationRequest) => !!r.course_id && r.status === "pending" && !r.requested_class_id;
const groupColumns: DataTableColumn[] = [
  { key: "index", label: "STT", className: "w-14 text-center" },
  { key: "course", label: "Khóa học", className: "min-w-48" },
  { key: "pattern", label: "Lịch học", className: "whitespace-nowrap" },
  { key: "shift", label: "Ca học", className: "whitespace-nowrap" },
  { key: "count", label: "Chờ / Tối thiểu", className: "whitespace-nowrap" },
  { key: "oldest", label: "Đăng ký sớm nhất", className: "whitespace-nowrap" },
  { key: "status", label: "Trạng thái", className: "whitespace-nowrap" },
  { key: "actions", label: "Thao tác", className: "text-center" },
];

function GroupBadge({ group }: { group: DemandGroup }) {
  return <span className={`inline-flex whitespace-nowrap rounded-full px-2.5 py-1 text-xs font-semibold ${group.minimum_reached ? "bg-green-100 text-green-800" : "bg-amber-100 text-amber-800"}`}>
    {group.minimum_reached ? "Đủ sĩ số" : group.default_min_students === null ? "Chưa cấu hình sĩ số" : "Chưa đủ sĩ số"}
  </span>;
}

export default function AdminRegistrationRequests({ token, view, setView, search, setSearch, classes, classLoading, role = "admin", onClassCreated }: {
  token: string; view: RequestView; setView: Dispatch<SetStateAction<RequestView>>;
  search: string; setSearch: Dispatch<SetStateAction<string>>; classes: RegistrationClassOption[]; classLoading: boolean;
  role?: "admin" | "consultant"; onClassCreated: () => void;
}) {
  const [items, setItems] = useState<RegistrationRequest[]>([]);
  const [total, setTotal] = useState(0);
  const [revision, setRevision] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [toast, setToast] = useState("");
  const [selected, setSelected] = useState<RegistrationRequest[]>([]);
  const [dialog, setDialog] = useState<{ request: RegistrationRequest; mode: "review" | "detail" | "history" } | null>(null);
  const [assignment, setAssignment] = useState<RegistrationRequest[] | null>(null);
  const [action, setAction] = useState<{ request: RegistrationRequest; action: DemandAction } | null>(null);
  const [menu, setMenu] = useState<{ request: RegistrationRequest; anchor: HTMLButtonElement } | null>(null);
  const [summaryState, setSummaryState] = useState<{ key: string; data: Summary | null; error: string } | null>(null);
  const [mode, setMode] = useState<"groups" | "group" | "requests">("groups");
  const [focusedGroup, setFocusedGroup] = useState<DemandGroup | null>(null);
  const [groupStatus, setGroupStatus] = useState("");
  const [groupPage, setGroupPage] = useState(1);
  const [groupLimit, setGroupLimit] = useState(10);
  const groupOrigin = useRef<{ view: RequestView; search: string; triggerId: string } | null>(null);
  const returnFocus = useRef<string | null>(null);
  const detailHeading = useRef<HTMLHeadingElement>(null);
  const menuId = useId();
  const lastTrigger = useRef<HTMLButtonElement | null>(null);
  const summaryQuery = mode === "groups" ? view.q : "";
  const summaryKey = `${token}|${view.courseId}|${summaryQuery}|${revision}`;
  const summary = summaryState?.key === summaryKey ? summaryState.data : null;
  const summaryError = summaryState?.key === summaryKey ? summaryState.error : "";
  const summaryLoading = summaryState?.key !== summaryKey;
  const courseOptions = summaryState?.data?.courses ?? [];

  useEffect(() => {
    if (mode !== "groups" || summaryLoading || !returnFocus.current) return;
    const trigger = document.getElementById(returnFocus.current) ?? document.getElementById("demand-search");
    returnFocus.current = null;
    trigger?.focus({ preventScroll: true }); trigger?.scrollIntoView({ block: "nearest" });
  }, [mode, summaryLoading]);

  useEffect(() => {
    const controller = new AbortController();
    const params = new URLSearchParams({ q: summaryQuery });
    if (view.courseId) params.set("course_id", view.courseId);
    apiRequest<Summary>(token, `/staff/registration-requests/demand-summary?${params}`, { signal: controller.signal })
      .then((data) => { if (!controller.signal.aborted) setSummaryState({ key: summaryKey, data, error: "" }); })
      .catch((failure) => { if (!controller.signal.aborted) setSummaryState({ key: summaryKey, data: null, error: registrationError(failure) }); });
    return () => controller.abort();
  }, [token, summaryQuery, view.courseId, summaryKey]);

  useEffect(() => {
    if (mode === "groups" || search.trim() !== view.q) return;
    const controller = new AbortController();
    let redirected = false;
    const params = new URLSearchParams({ q: view.q, limit: String(view.limit), offset: String((view.page - 1) * view.limit), sort_order: view.status === "pending" ? "asc" : "desc" });
    for (const [key, value] of [["status", view.status], ["class_id", view.classId], ["course_id", view.courseId], ["study_pattern", view.pattern], ["shift_code", view.shift]]) if (value) params.set(key, value);
    apiRequest<{ items: RegistrationRequest[]; total: number }>(token, `/staff/registration-requests?${params}`, { signal: controller.signal }).then((data) => {
      if (controller.signal.aborted) return;
      const lastPage = Math.max(1, Math.ceil(data.total / view.limit));
      if (view.page > lastPage) { redirected = true; setView((current) => ({ ...current, page: lastPage })); return; }
      setItems(data.items); setTotal(data.total); setError("");
    }).catch((failure) => { if (!controller.signal.aborted) { setItems([]); setTotal(0); setError(registrationError(failure)); } })
      .finally(() => { if (!controller.signal.aborted && !redirected) setLoading(false); });
    return () => controller.abort();
  }, [token, search, view, revision, setView, mode]);
  useEffect(() => {
    const q = search.trim();
    if (q === view.q) return;
    const timer = window.setTimeout(() => { setLoading(true); setMenu(null); setSelected([]); if (mode === "groups") setGroupPage(1); setView((current) => ({ ...current, q, page: 1 })); }, 350);
    return () => window.clearTimeout(timer);
  }, [search, view.q, setView, mode]);
  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(""), 6000);
    return () => window.clearTimeout(timer);
  }, [toast]);

  function reload() { setLoading(true); setMenu(null); setRevision((current) => current + 1); }
  function changeView(change: Partial<RequestView>) {
    setLoading(true); setMenu(null); setError("");
    if (Object.keys(change).some((key) => !["page", "limit"].includes(key))) setSelected([]);
    setView((current) => ({ ...current, ...change, q: change.q ?? search.trim(), ...(search.trim() !== current.q ? { page: 1 } : {}) }));
  }
  function openGroup(group: DemandGroup, triggerId: string) {
    groupOrigin.current = { view: { ...view, q: search.trim() }, search, triggerId };
    setFocusedGroup(group); setMode("group"); setSearch("");
    changeView({ q: "", courseId: group.course_id, pattern: group.study_pattern, shift: group.shift_code, status: "pending", classId: "", page: 1 });
    requestAnimationFrame(() => detailHeading.current?.focus());
  }
  function backToGroups() {
    const origin = groupOrigin.current;
    setMode("groups"); setFocusedGroup(null); setSelected([]); setMenu(null);
    setSearch(origin?.search ?? "");
    setView(origin?.view ?? { ...view, q: "", pattern: "", shift: "", classId: "", status: "pending", page: 1 });
    returnFocus.current = origin?.triggerId ?? "demand-search";
  }
  function open(request: RegistrationRequest, mode: "review" | "detail" | "history") { lastTrigger.current = menu?.anchor ?? lastTrigger.current; setMenu(null); setDialog({ request, mode }); }
  function openAction(nextAction: DemandAction) {
    if (!menu) return;
    lastTrigger.current = menu.anchor; setAction({ request: menu.request, action: nextAction }); setMenu(null);
  }
  function closeDialogs() {
    setDialog(null); setAction(null); setAssignment(null);
    requestAnimationFrame(() => { if (lastTrigger.current?.isConnected) lastTrigger.current.focus(); else document.getElementById("registration-search")?.focus(); });
  }
  function success(message: string) { closeDialogs(); setSelected([]); setToast(message); reload(); }
  const canBulk = !!view.courseId && !!view.pattern && !!view.shift && view.status === "pending";
  const selectable = items.filter(waiting);
  const visibleSelected = selectable.filter((r) => selected.some((s) => s.id === r.id)).length;
  const classOptions = new Map(classes.map((item) => [item.id, item.name]));
  if (role === "consultant") items.forEach((item) => { if (item.requested_class_id && item.requested_class_name) classOptions.set(item.requested_class_id, item.requested_class_name); });
  if (view.classId && !classOptions.has(view.classId)) classOptions.set(view.classId, `Mã lớp ${view.classId}`);
  const groups = [...(summary?.groups ?? [])]
    .filter((group) => !groupStatus || (groupStatus === "ready" ? group.minimum_reached : !group.minimum_reached))
    .sort((a, b) => Number(!!b.minimum_reached) - Number(!!a.minimum_reached));
  const groupPageCount = Math.max(1, Math.ceil(groups.length / groupLimit));
  const visibleGroupPage = Math.min(groupPage, groupPageCount);
  const groupOffset = (visibleGroupPage - 1) * groupLimit;
  const pageGroups = groups.slice(groupOffset, groupOffset + groupLimit);
  const activeGroup = focusedGroup && (summary?.groups.find((group) => group.course_id === focusedGroup.course_id && group.study_pattern === focusedGroup.study_pattern && group.shift_code === focusedGroup.shift_code)
    ?? { ...focusedGroup, waiting_students: 0, minimum_reached: false });
  const tableColumns = columns.filter((column) => mode !== "group" || !["course", "preferences"].includes(column.key)).map((column) => column.key === "selection" ? { ...column, label: <input type="checkbox" aria-label="Chọn tất cả học viên trong trang" className={`size-4 accent-pororo-active ${focusRing}`} disabled={!canBulk || loading || !selectable.length}
    ref={(node) => { if (node) node.indeterminate = visibleSelected > 0 && visibleSelected < selectable.length; }} checked={!!selectable.length && visibleSelected === selectable.length}
    onChange={(event) => setSelected((current) => event.target.checked ? [...current.filter((s) => !selectable.some((r) => r.id === s.id)), ...selectable] : current.filter((s) => !selectable.some((r) => r.id === s.id)))} /> } : column);

  return <section className="min-w-0 space-y-4 text-pororo-ink" aria-busy={mode === "groups" ? summaryLoading : loading}>
    {toast && <p role="status" className="rounded-lg bg-green-50 p-3 text-sm text-green-800">{toast}</p>}
    {mode === "groups" ? <>
      <div className="grid items-end gap-3 sm:grid-cols-2 xl:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)_minmax(0,1fr)_auto]">
        <label className="min-w-0 space-y-1 text-sm font-semibold">Tìm kiếm<Input id="demand-search" type="search" maxLength={150} placeholder="Học viên, email, khóa học…" value={search} onChange={(event) => setSearch(event.target.value)} /></label>
        <label className="min-w-0 space-y-1 text-sm font-semibold">Khóa học<Select name="demand-course" value={view.courseId} onChange={(event) => { setGroupPage(1); changeView({ courseId: event.target.value, pattern: "", shift: "", classId: "", page: 1 }); }}>
          <option value="">Tất cả khóa học</option>{courseOptions.map((course) => <option key={course.id} value={course.id}>{course.name}{course.status === "inactive" ? " (Ngừng hoạt động)" : ""}</option>)}
        </Select></label>
        <label className="min-w-0 space-y-1 text-sm font-semibold">Trạng thái nhóm<Select value={groupStatus} onChange={(event) => { setGroupStatus(event.target.value); setGroupPage(1); }}>
          <option value="">Tất cả nhóm</option><option value="ready">Đủ sĩ số</option><option value="waiting">Chưa đủ / Chưa cấu hình sĩ số</option>
        </Select></label>
        <div className="flex gap-2"><Button variant="secondary" disabled={summaryLoading} onClick={reload}>Tải lại</Button><Button variant="secondary" onClick={() => { setSearch(""); setGroupStatus(""); setGroupPage(1); changeView({ q: "", courseId: "", pattern: "", shift: "", classId: "", status: "pending", page: 1 }); }}>Xóa lọc</Button></div>
      </div>
      {summaryLoading ? <p role="status" className="py-6 text-center text-sm">Đang tổng hợp nhu cầu…</p> : summaryError ? <div role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-800"><p>{summaryError}</p><Button variant="secondary" onClick={reload}>Thử tải lại tổng hợp</Button></div> : summary && <>
        <dl className="grid gap-3 border-y border-pororo-border py-3 sm:grid-cols-3">
          {[["Học viên chờ xếp lớp", summary.total_waiting_students], ["Nhóm nhu cầu", summary.total_groups], ["Nhóm đạt sĩ số tối thiểu", summary.groups_at_minimum]].map(([label, value]) => <div key={label} className="flex items-center justify-between gap-3 sm:justify-start"><dt className="text-sm text-pororo-ink/75">{label}</dt><dd className="text-xl font-bold tabular-nums">{value}</dd></div>)}
        </dl>
        <div className="overflow-hidden rounded-xl border border-pororo-border">
          <DataTable caption="Nhóm nhu cầu đăng ký" columns={groupColumns} scrollLabel="Bảng nhóm nhu cầu có thể cuộn ngang">
            {!pageGroups.length ? <tr><td colSpan={groupColumns.length} className="p-6 text-center">Không có nhóm nhu cầu phù hợp với bộ lọc hiện tại.</td></tr> : pageGroups.map((group, index) => {
              const id = `demand-group-${group.course_id}-${group.study_pattern}-${group.shift_code}`;
              return <tr key={id} className={tableStyles.row}>
                <td className={tableStyles.indexCell}>{groupOffset + index + 1}</td>
                <td className={cell}><p className="max-w-72 wrap-anywhere font-semibold">{group.course_name}</p></td>
                <td className={`${cell} whitespace-nowrap`}>{patternLabels[group.study_pattern]}</td>
                <td className={`${cell} whitespace-nowrap`}>{shiftLabels[group.shift_code]}</td>
                <td className={`${cell} whitespace-nowrap tabular-nums`}><strong>{group.waiting_students}</strong> / {group.default_min_students ?? "Chưa cấu hình"}</td>
                <td className={`${cell} whitespace-nowrap tabular-nums`}>{group.oldest_registration_at ? formatDateTime(group.oldest_registration_at) : "Chưa có đăng ký"}</td>
                <td className={cell}><GroupBadge group={group} /></td>
                <td className={tableStyles.actionCell}><Button id={id} variant="secondary" className="whitespace-nowrap" onClick={() => openGroup(group, id)}>Xem nhóm<span className="sr-only"> {group.course_name}, {patternLabels[group.study_pattern]}, {shiftLabels[group.shift_code]}</span></Button></td>
              </tr>;
            })}
          </DataTable>
          <Pagination page={visibleGroupPage} pageSize={groupLimit} total={groups.length} itemCount={pageGroups.length} ariaLabel="Phân trang nhóm nhu cầu" onPageChange={setGroupPage} onPageSizeChange={(limit) => { setGroupLimit(limit); setGroupPage(1); }} />
        </div>
        <p className="text-xs text-pororo-ink/75">Đủ sĩ số phản ánh nhu cầu theo mức tối thiểu mặc định; lớp vẫn cần đáp ứng các điều kiện khai giảng.</p>
      </>}
      <Button variant="secondary" onClick={(event) => { groupOrigin.current = { view: { ...view, q: search.trim() }, search, triggerId: event.currentTarget.id }; setMode("requests"); setLoading(true); }} id="demand-records">Tra cứu hồ sơ đăng ký</Button>
    </> : <>
      <Button variant="secondary" onClick={backToGroups}>Quay lại nhóm nhu cầu</Button>
      {mode === "group" && activeGroup ? <>
        <div className="flex flex-wrap items-start justify-between gap-3 border-b border-pororo-border pb-3">
          <div className="min-w-0"><h3 ref={detailHeading} tabIndex={-1} className={`wrap-anywhere text-lg font-bold ${focusRing}`}>{activeGroup.course_name}</h3>
            <p className="mt-1 text-sm">{patternLabels[activeGroup.study_pattern]} · {shiftLabels[activeGroup.shift_code]}</p>
            <p className="mt-1 text-sm tabular-nums">{summaryLoading ? "Đang cập nhật số học viên…" : summaryError ? "Chưa tải được tổng số học viên" : <><strong>{activeGroup.waiting_students}</strong> học viên chờ · Tối thiểu <strong>{activeGroup.default_min_students ?? "Chưa cấu hình"}</strong></>}</p>
          </div>
          {!summaryLoading && !summaryError && <GroupBadge group={activeGroup} />}
        </div>
        {summaryError && <p role="alert" className="text-sm text-red-800">{summaryError} <Button variant="secondary" onClick={reload}>Tải lại</Button></p>}
      </> : <h3 className="text-lg font-bold">Tra cứu hồ sơ đăng ký</h3>}
      <div className="flex flex-wrap items-end gap-3">
        <label className="min-w-48 flex-1 space-y-1 text-sm font-semibold">Tìm học viên<Input id="registration-search" name="registration-search" type="search" autoComplete="off" maxLength={150} placeholder="Tên học viên, email, điện thoại…" value={search} onChange={(event) => setSearch(event.target.value)} /></label>
        <Button variant="secondary" disabled={loading} onClick={reload}>Tải lại</Button>
        <Button disabled={!canBulk || !selected.length || selected.length > 100 || loading} onClick={(event) => { lastTrigger.current = event.currentTarget; setAssignment(selected); }}>Xếp lớp ({selected.length})</Button>
      </div>
      {mode === "requests" && <div className="grid items-end gap-3 sm:grid-cols-2 xl:grid-cols-3">
        <label className="min-w-0 space-y-1 text-sm font-semibold">Khóa học<Select value={view.courseId} onChange={(event) => changeView({ courseId: event.target.value, page: 1 })}><option value="">Tất cả khóa học</option>{courseOptions.map((course) => <option key={course.id} value={course.id}>{course.name}</option>)}</Select></label>
        <label className="min-w-0 space-y-1 text-sm font-semibold">Lịch mong muốn<Select name="demand-pattern" value={view.pattern} onChange={(event) => changeView({ pattern: event.target.value as RequestView["pattern"], page: 1 })}><option value="">Tất cả lịch</option>{Object.entries(patternLabels).map(([value,label]) => <option key={value} value={value}>{label}</option>)}</Select></label>
        <label className="min-w-0 space-y-1 text-sm font-semibold">Ca mong muốn<Select name="demand-shift" value={view.shift} onChange={(event) => changeView({ shift: event.target.value as RequestView["shift"], page: 1 })}><option value="">Tất cả ca</option>{Object.entries(shiftLabels).map(([value,label]) => <option key={value} value={value}>{label}</option>)}</Select></label>
        <label className="min-w-0 space-y-1 text-sm font-semibold">Lớp đã gắn<Select name="registration-class" disabled={classLoading} value={view.classId} onChange={(event) => changeView({ classId: event.target.value, page: 1 })}><option value="">Tất cả lớp</option>{Array.from(classOptions,([id,name]) => <option key={id} value={id}>{name}</option>)}</Select></label>
        <label className="min-w-0 space-y-1 text-sm font-semibold">Trạng thái<Select name="registration-status" value={view.status} onChange={(event) => changeView({ status: event.target.value as RequestView["status"], page: 1 })}><option value="">Tất cả trạng thái</option><option value="pending">Chờ xếp lớp</option><option value="approved">Đã ghi danh</option><option value="rejected">Đã từ chối</option><option value="cancelled">Đã hủy yêu cầu</option></Select></label>
        <Button variant="secondary" onClick={() => { setSearch(""); changeView({ q: "", courseId: "", pattern: "", shift: "", classId: "", status: "pending", page: 1 }); }}>Xóa bộ lọc</Button>
      </div>}
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-pororo-ink/75">
        <p aria-live="polite">Đã chọn {selected.length} học viên{canBulk ? " · Giữ lựa chọn qua các trang, tối đa 100 học viên/lần." : " · Chọn khóa, lịch, ca và trạng thái Chờ xếp lớp để chọn hàng loạt."}</p>
        {selected.length > 0 && <Button variant="secondary" onClick={() => setSelected([])}>Bỏ chọn tất cả</Button>}
      </div>
      <div className="overflow-hidden rounded-xl border border-pororo-border">
        <DataTable caption={mode === "group" ? "Học viên trong nhóm nhu cầu" : "Hồ sơ đăng ký của học viên"} columns={tableColumns} scrollLabel="Bảng học viên có thể cuộn ngang">
          {loading ? <tr><td colSpan={tableColumns.length} role="status" className="p-6 text-center">Đang tải hồ sơ đăng ký…</td></tr>
            : error ? <tr><td colSpan={tableColumns.length} className="p-6 text-center"><p role="alert" className="mb-3 text-red-800">{error}</p><Button variant="secondary" onClick={reload}>Thử tải lại</Button></td></tr>
            : !items.length ? <tr><td colSpan={tableColumns.length} className="p-6 text-center">Không có yêu cầu phù hợp với bộ lọc hiện tại.</td></tr>
            : items.map((item,index) => <tr key={item.id} className={tableStyles.row}>
              <td className={cell}><input type="checkbox" aria-label={`Chọn học viên ${item.student_name}`} className={`size-4 accent-pororo-active ${focusRing}`} disabled={!canBulk || !waiting(item)} checked={selected.some((s) => s.id === item.id)} onChange={(event) => setSelected((current) => event.target.checked ? [...current, item] : current.filter((s) => s.id !== item.id))} /></td>
              <td className={`${tableStyles.indexCell} align-middle tabular-nums`}>{(view.page - 1) * view.limit + index + 1}</td>
              <td className={cell}><div className="flex min-w-44 items-center gap-2"><AccountAvatar name={item.student_name} /><p className="max-w-64 wrap-anywhere font-semibold">{item.student_name}</p></div></td>
              {mode !== "group" && <><td className={cell}><p className="min-w-40 wrap-anywhere font-semibold">{item.requested_course_name}</p>{item.requested_class_name && <p className="mt-1 text-xs text-pororo-ink/75">Lớp: {item.requested_class_name}</p>}</td>
              <td className={`${cell} whitespace-nowrap`}>{item.study_pattern && item.shift_code ? <><p>{patternLabels[item.study_pattern]}</p><p className="text-xs">{shiftLabels[item.shift_code]}</p></> : "Theo hồ sơ lớp cũ"}</td></>}
              <td className={`${cell} whitespace-nowrap tabular-nums`}>{dateLabel(item.created_at)}</td>
              <td className={cell}><RequestStatusBadge status={item.status} label={item.course_id && item.status === "pending" ? "Chờ xếp lớp" : undefined} /></td>
              <td className={tableStyles.actionCell}><div className="flex items-center justify-center gap-2 whitespace-nowrap">
                <Button variant="secondary" onClick={(event) => { lastTrigger.current = event.currentTarget; open(item, item.status === "pending" && !item.course_id ? "review" : "detail"); }}>{item.status === "pending" && !item.course_id ? "Xét duyệt cũ" : "Chi tiết"}</Button>
                <ActionMenuTrigger aria-label={`Thao tác yêu cầu của ${item.student_name}`} aria-expanded={menu?.request.id === item.id} aria-controls={menu?.request.id === item.id ? menuId : undefined} onClick={(event) => setMenu(menu?.request.id === item.id ? null : { request: item, anchor: event.currentTarget })} />
              </div></td>
            </tr>)}
        </DataTable>
        <Pagination page={view.page} pageSize={view.limit} total={total} itemCount={items.length} loading={loading} disabled={loading || !!error || !!dialog || !!assignment || !!action} ariaLabel="Phân trang nhu cầu đăng ký" onPageChange={(page) => changeView({ page })} onPageSizeChange={(limit) => changeView({ limit, page: 1 })} />
      </div>
    </>}
    {menu && <ActionMenu id={menuId} ariaLabel="Thao tác nhu cầu đăng ký" anchor={menu.anchor} onClose={() => setMenu(null)} items={[
      { id: "detail", label: "Xem chi tiết", onSelect: () => open(menu.request, "detail") },
      ...(waiting(menu.request) ? [
        { id: "assign", label: "Xếp lớp", onSelect: () => { lastTrigger.current = menu.anchor; setAssignment([menu.request]); setMenu(null); } },
        { id: "preferences", label: "Điều chỉnh nguyện vọng", onSelect: () => openAction("preferences") },
        { id: "cancel", label: "Hủy yêu cầu", danger: true, onSelect: () => openAction("cancel") },
        { id: "reject", label: "Từ chối yêu cầu", danger: true, onSelect: () => openAction("reject") },
      ] : []),
      { id: "history", label: "Xem lịch sử", onSelect: () => open(menu.request, "history") },
    ]} />}
    {dialog && <RegistrationRequestDialog key={dialog.request.id} token={token} request={dialog.request} initialMode={dialog.mode} onClose={closeDialogs} onReload={reload} onSuccess={success} />}
    {action && <DemandActionDialog key={`${action.request.id}-${action.action}`} token={token} request={action.request} action={action.action} onClose={closeDialogs} onSuccess={success} />}
    {assignment && <DemandAssignmentDialog key={assignment.map((r) => r.id).join()} token={token} requests={assignment} onClose={closeDialogs} onReload={reload} onClassCreated={onClassCreated} onAssigned={(count) => success(`Đã xếp lớp và ghi danh ${count} học viên thành công`)} />}
  </section>;
}
