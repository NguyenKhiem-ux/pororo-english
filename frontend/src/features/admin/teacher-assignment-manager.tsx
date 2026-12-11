"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { adminRequest, loadAdminOptions } from "@/lib/api/admin-api";
import { ActionMenu, ActionMenuTrigger } from "@/components/ui/action-menu";
import { Button } from "@/components/ui/button";
import { DataTable, type DataTableColumn } from "@/components/ui/data-table";
import { Input, Select } from "@/components/ui/form-controls";
import { ConfirmDialog, Modal } from "@/components/ui/modal";
import { Pagination } from "@/components/ui/pagination";
import { tableStyles } from "@/components/ui/styles";
import {
  AssignmentForm, AssignmentHistory, ClassInformation, assignmentError, classStatusLabels, patternLabels, shiftLabels, timeLabel,
  type Assignment, type AssignmentClass,
} from "./teacher-assignment-ui";

type Query = { q: string; course_id: string; assignment_status: "" | "assigned" | "unassigned"; limit: number; offset: number };
type ListResult = { items: AssignmentClass[]; total: number; stats: { assigned: number; unassigned: number; total: number } };
type DialogState = { kind: "form"; row?: AssignmentClass } | { kind: "details" | "cancel"; row: AssignmentClass } | { kind: "history"; classId: string };
const columns: DataTableColumn[] = [
  { key: "index", label: "STT", className: "w-[5%] text-center whitespace-nowrap" },
  { key: "class", label: "Tên lớp", className: "w-[14%] whitespace-nowrap" },
  { key: "course", label: "Khóa học", className: "w-[17%] whitespace-nowrap" },
  { key: "teacher", label: "Giáo viên phụ trách", className: "w-[23%] whitespace-nowrap" },
  { key: "schedule", label: "Lịch học", className: "w-[13%] whitespace-nowrap" },
  { key: "status", label: "Trạng thái", className: "w-[12%] whitespace-nowrap" },
  { key: "actions", label: "Thao tác", className: "w-[16%] text-center whitespace-nowrap" },
];
const cell = `${tableStyles.cell} align-middle lg:py-2.5`;

function AssignmentIcon({ kind, className = "" }: { kind: "person" | "check" | "classes"; className?: string }) {
  return <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" className={`h-5 w-5 shrink-0 ${className}`}>
    {kind === "person" ? <><circle cx="12" cy="7" r="4" /><path d="M4 21v-2a8 8 0 0 1 16 0v2" /></> : kind === "check" ? <path d="m5 12 4 4L19 6" /> : <><path d="m12 3 10 5-10 5L2 8l10-5ZM2 12l10 5 10-5M2 16l10 5 10-5" /></>}
  </svg>;
}

export default function TeacherAssignmentManager({ token }: { token: string }) {
  const [data, setData] = useState<ListResult | null>(null);
  const [courses, setCourses] = useState<{ id: string; name: string }[]>([]);
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState<Query>({ q: "", course_id: "", assignment_status: "", limit: 10, offset: 0 });
  const [revision, setRevision] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [optionsError, setOptionsError] = useState("");
  const [toast, setToast] = useState("");
  const [menu, setMenu] = useState<{ row: AssignmentClass; anchor: HTMLButtonElement } | null>(null);
  const [modal, setModal] = useState<DialogState | null>(null);
  const [saving, setSaving] = useState(false);
  const [modalError, setModalError] = useState("");
  const submitting = useRef(false);
  const closeMenu = useCallback(() => setMenu(null), []);

  useEffect(() => {
    const controller = new AbortController();
    let redirected = false;
    const params = new URLSearchParams({ q: query.q, limit: String(query.limit), offset: String(query.offset) });
    if (query.course_id) params.set("course_id", query.course_id);
    if (query.assignment_status) params.set("assignment_status", query.assignment_status);
    adminRequest<ListResult>(token, `/teacher-assignments/classes?${params}`, { signal: controller.signal }).then((result) => {
      if (controller.signal.aborted) return;
      if (query.offset > 0 && query.offset >= result.total) {
        redirected = true;
        setQuery((current) => ({ ...current, offset: Math.max(0, Math.ceil(result.total / current.limit) - 1) * current.limit }));
        return;
      }
      setData(result); setError("");
    }).catch((failure) => { if (!controller.signal.aborted) { setData(null); setError(assignmentError(failure)); } })
      .finally(() => { if (!controller.signal.aborted && !redirected) setLoading(false); });
    return () => controller.abort();
  }, [token, query, revision]);
  useEffect(() => {
    const controller = new AbortController();
    loadAdminOptions<{ id: string; name: string }>(token, "/courses", controller.signal).then((items) => {
      if (!controller.signal.aborted) { setCourses(items); setOptionsError(""); }
    }).catch((failure) => { if (!controller.signal.aborted) setOptionsError(assignmentError(failure)); });
    return () => controller.abort();
  }, [token, revision]);
  useEffect(() => {
    const value = search.trim();
    if (value === query.q) return;
    const timer = window.setTimeout(() => {
      setLoading(true); setError(""); setMenu(null); setQuery((current) => ({ ...current, q: value, offset: 0 }));
    }, 350);
    return () => window.clearTimeout(timer);
  }, [search, query.q]);
  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(""), 5000);
    return () => window.clearTimeout(timer);
  }, [toast]);

  function changeQuery(change: Partial<Query>) {
    setMenu(null); setLoading(true); setError("");
    setQuery((current) => ({ ...current, ...change, q: search.trim(), ...(search.trim() !== current.q ? { offset: 0 } : {}) }));
  }
  function refresh() { setLoading(true); setError(""); setMenu(null); setRevision((value) => value + 1); }
  function open(dialog: DialogState) { setMenu(null); setModalError(""); setModal(dialog); }
  async function cancel(row: AssignmentClass) {
    if (submitting.current || !row.assignment || row.has_scheduled_sessions) return;
    submitting.current = true; setSaving(true); setModalError("");
    try {
      await adminRequest<Assignment>(token, `/teacher-assignments/${row.assignment.id}/cancel`, { method: "POST" });
      setModal(null); setToast("Đã hủy phân công; lịch sử được giữ lại."); refresh();
    } catch (failure) { setModalError(assignmentError(failure)); }
    finally { submitting.current = false; setSaving(false); }
  }

  const items = data?.items ?? [];
  return <section className="mx-auto max-w-[1380px] space-y-6 text-pororo-ink">
    <div className="flex flex-wrap items-center justify-between gap-4">
      <div><h2 className="text-2xl font-extrabold sm:text-[28px]">Phân công giáo viên</h2><p className="mt-2 text-sm text-pororo-ink/75">Theo dõi lớp đã có giáo viên, lớp chưa phân công và thao tác nhanh theo từng lớp học.</p></div>
      <div className="flex flex-wrap gap-3">
        <Button variant="secondary" onClick={() => open({ kind: "history", classId: "" })}>Lịch sử phân công</Button>
        <Button onClick={() => open({ kind: "form" })}><span aria-hidden="true" className="mr-2 text-lg leading-none">+</span>Phân công giáo viên</Button>
      </div>
    </div>
    <section aria-label="Phân công theo lớp học" aria-busy={loading} className="rounded-2xl border border-pororo-border bg-white">
      <div className="grid items-end gap-4 p-4 sm:grid-cols-2 sm:p-5 xl:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)_minmax(0,1fr)]">
        <div className="relative min-w-0 sm:col-span-2 xl:col-span-1">
          <label htmlFor="assignment-search" className="sr-only">Tìm lớp, tên hoặc email giáo viên</label>
          <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" className="pointer-events-none absolute left-3.5 top-3 h-5 w-5 stroke-current text-pororo-ink/65" strokeWidth="1.8" strokeLinecap="round"><circle cx="10.5" cy="10.5" r="6.5" /><path d="m16 16 4 4" /></svg>
          <Input id="assignment-search" name="assignment-search" autoComplete="off" maxLength={150} placeholder="Tìm lớp hoặc giáo viên…" className="pl-11" value={search} onChange={(event) => { setSearch(event.target.value); setMenu(null); }} />
        </div>
        <label className="min-w-0 space-y-2 text-sm font-semibold"><span className="block">Khóa học</span>
          <Select name="assignment-course" value={query.course_id} onChange={(event) => changeQuery({ course_id: event.target.value, offset: 0 })}>
            <option value="">Tất cả khóa học</option>{courses.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
          </Select>
        </label>
        <label className="min-w-0 space-y-2 text-sm font-semibold"><span className="block">Trạng thái phân công</span>
          <Select name="assignment-status" value={query.assignment_status} onChange={(event) => changeQuery({ assignment_status: event.target.value as Query["assignment_status"], offset: 0 })}>
            <option value="">Tất cả</option><option value="assigned">Đã phân công</option><option value="unassigned">Chưa phân công</option>
          </Select>
        </label>
      </div>
      {optionsError && <p role="alert" className="px-5 pb-3 text-sm text-red-800">Không thể tải bộ lọc khóa học: {optionsError} <Button variant="secondary" onClick={refresh}>Thử lại</Button></p>}
      <div className="grid gap-3 px-4 pb-5 sm:grid-cols-3 sm:px-5" aria-label="Thống kê phân công theo bộ lọc">
        {([
          { label: "Chưa phân công", value: data?.stats.unassigned, color: "bg-amber-50 text-amber-800", icon: "person" },
          { label: "Đã phân công", value: data?.stats.assigned, color: "bg-green-50 text-green-800", icon: "check" },
          { label: "Tổng lớp", value: data?.stats.total, color: "bg-pororo-header text-pororo-ink", icon: "classes" },
        ] as const).map((stat) => <div key={stat.label} className={`flex items-center gap-3 rounded-2xl px-4 py-3 ${stat.color}`}>
          <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-white/60"><AssignmentIcon kind={stat.icon} /></span>
          <div><p className="text-sm">{stat.label}</p><p className="mt-0.5 text-2xl font-extrabold tabular-nums">{loading ? "—" : stat.value ?? "—"}</p></div>
        </div>)}
      </div>
      <p className="px-5 pb-4 text-xs text-pororo-ink/75">Các lớp Chờ mở và Đang học theo bộ lọc hiện tại; thống kê tính trên tất cả các trang. <span id="assignment-restriction">Phân công còn buổi đã xếp lịch chưa thể đổi/hủy.</span></p>
      {toast && <p role="status" className="mx-5 mb-4 rounded-lg bg-green-50 p-3 text-sm text-green-800">{toast}</p>}
      <p className="px-5 pb-3 text-xs text-pororo-ink/75 sm:hidden">Vuốt ngang để xem đầy đủ bảng.</p>
      <DataTable caption="Phân công giáo viên theo lớp học" columns={columns}>
        {loading ? <tr><td colSpan={7} className="p-6 text-center" role="status">Đang tải phân công giáo viên…</td></tr> : error ? <tr><td colSpan={7} className="p-6 text-center"><p role="alert" className="mb-3 text-red-800">{error}</p><Button variant="secondary" onClick={refresh}>Thử tải lại</Button></td></tr> : !items.length ? <tr><td colSpan={7} className="p-6 text-center text-pororo-ink/75">Không có lớp Chờ mở hoặc Đang học phù hợp với bộ lọc.</td></tr> : items.map((item, index) => {
          const assignment = item.assignment;
          const initials = assignment?.teacher_name.trim().split(/\s+/u).slice(-2).map((part) => part[0]).join("");
          return <tr key={item.id} className={assignment ? tableStyles.row : "border-t border-pororo-border bg-amber-50/60 hover:bg-amber-50"}>
            <td className={`${tableStyles.indexCell} align-middle tabular-nums lg:py-2.5`}>{query.offset + index + 1}</td>
            <td className={cell}><p className="min-w-28 break-words font-semibold">{item.name}</p><p className="mt-0.5 text-xs text-pororo-ink/75">{classStatusLabels[item.status]}</p></td>
            <td className={cell}><p className="min-w-32 break-words">{item.course_name}</p></td>
            <td className={cell}>{assignment ? <div className="flex min-w-44 items-center gap-2.5">
              <span aria-hidden="true" className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-pororo-hover text-xs font-bold">{initials}</span>
              <div className="min-w-0"><p className="break-words font-medium">{assignment.teacher_name}</p><p className="mt-0.5 break-all text-xs text-pororo-ink/75">{assignment.teacher_email}</p></div>
            </div> : <div className="flex min-w-40 items-center gap-2 text-slate-600"><AssignmentIcon kind="person" /><span>Chưa có giáo viên</span></div>}</td>
            <td className={`${cell} whitespace-nowrap`}><p>{patternLabels[item.study_pattern] ?? "—"}</p><p className="mt-0.5 text-xs text-pororo-ink/75">{shiftLabels[item.shift_code] ?? "—"}</p></td>
            <td className={cell}><span className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 py-1 text-xs font-semibold ${assignment ? "bg-green-100 text-green-800" : "bg-amber-100 text-amber-800"}`}>
              <span aria-hidden="true" className={`h-1.5 w-1.5 rounded-full ${assignment ? "bg-green-600" : "bg-amber-500"}`} />{assignment ? "Đã phân công" : "Chưa phân công"}
            </span></td>
            <td className={`${tableStyles.actionCell} align-middle lg:py-2.5`}>
              <div className="flex items-center justify-center gap-2 whitespace-nowrap">
                {assignment ? <>
                  <Button variant="secondary" disabled={item.has_scheduled_sessions} aria-describedby={item.has_scheduled_sessions ? "assignment-restriction" : undefined} aria-label={`Đổi giáo viên lớp ${item.name}`} onClick={() => open({ kind: "form", row: item })}>Đổi giáo viên</Button>
                  <Button variant="secondary" aria-label={`Lịch sử phân công lớp ${item.name}`} onClick={() => open({ kind: "history", classId: item.id })}>Lịch sử</Button>
                </> : <Button onClick={() => open({ kind: "form", row: item })} aria-label={`Phân công giáo viên lớp ${item.name}`}>Phân công</Button>}
                <ActionMenuTrigger aria-label={`Thao tác phân công lớp ${item.name}`} aria-expanded={menu?.row.id === item.id} aria-controls={menu?.row.id === item.id ? "assignment-actions" : undefined} onClick={(event) => setMenu({ row: item, anchor: event.currentTarget })} />
              </div>
            </td>
          </tr>;
        })}
      </DataTable>
      <Pagination page={Math.floor(query.offset / query.limit) + 1} pageSize={query.limit} total={data?.total ?? 0} itemCount={items.length} loading={loading} disabled={loading || Boolean(error)} ariaLabel="Phân trang phân công theo lớp"
        onPageChange={(page) => changeQuery({ offset: (page - 1) * query.limit })} onPageSizeChange={(limit) => changeQuery({ limit, offset: 0 })} />
    </section>
    {menu && <ActionMenu id="assignment-actions" ariaLabel={`Thao tác phân công lớp ${menu.row.name}`} anchor={menu.anchor} onClose={closeMenu} items={[
      { id: "details", label: "Xem chi tiết", onSelect: () => open({ kind: "details", row: menu.row }) },
      ...(!menu.row.assignment ? [{ id: "history", label: "Lịch sử phân công", onSelect: () => open({ kind: "history", classId: menu.row.id }) }] : []),
      ...(menu.row.assignment && !menu.row.has_scheduled_sessions ? [{ id: "cancel", label: "Hủy phân công", danger: true, onSelect: () => open({ kind: "cancel", row: menu.row }) }] : []),
    ]} />}
    {modal?.kind === "form" && <AssignmentForm token={token} row={modal.row} onClose={() => setModal(null)} onSaved={(changed) => {
      setModal(null); setToast(changed ? "Đã đổi giáo viên; phân công cũ được giữ trong lịch sử." : "Phân công giáo viên thành công."); refresh();
    }} />}
    {modal?.kind === "history" && <AssignmentHistory token={token} initialClassId={modal.classId} onClose={() => setModal(null)} />}
    {modal?.kind === "details" && <Modal title="Chi tiết phân công giáo viên" onClose={() => setModal(null)} footer={<Button variant="secondary" onClick={() => setModal(null)}>Đóng</Button>}>
      <div className="space-y-4 text-sm"><ClassInformation item={modal.row} />
        {modal.row.assignment ? <dl className="space-y-3">
          <div><dt className="text-xs text-pororo-ink/75">Giáo viên phụ trách</dt><dd className="mt-1 font-semibold">{modal.row.assignment.teacher_name}</dd><dd className="mt-1 break-all text-xs text-pororo-ink/75">{modal.row.assignment.teacher_email}</dd></div>
          <div><dt className="text-xs text-pororo-ink/75">Bắt đầu phân công</dt><dd className="mt-1">{timeLabel(modal.row.assignment.created_at)}</dd></div>
        </dl> : <p>Chưa có giáo viên đang hiệu lực.</p>}
        {modal.row.has_scheduled_sessions && <p className="rounded-lg bg-amber-50 p-3 text-amber-800">Phân công còn buổi học đã lên lịch. Backend không cho đổi hoặc hủy phân công trước khi xử lý các buổi này.</p>}
      </div>
    </Modal>}
    {modal?.kind === "cancel" && <ConfirmDialog title="Hủy phân công giáo viên?" size="compact" busy={saving} confirmLabel={saving ? "Đang hủy…" : "Hủy phân công"} cancelLabel="Đóng" onClose={() => setModal(null)} onConfirm={() => cancel(modal.row)}>
      <p className="text-sm">Hủy phân công <strong>{modal.row.assignment?.teacher_name}</strong> cho lớp <strong>{modal.row.name}</strong>? Lịch sử phân công được giữ lại.</p>
      {modalError && <p role="alert" className="mt-3 rounded-lg bg-red-50 p-3 text-sm text-red-800">{modalError}</p>}
    </ConfirmDialog>}
  </section>;
}
