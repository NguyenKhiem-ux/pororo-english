"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { adminRequest, loadAdminOptions } from "@/lib/api/admin-api";
import { ActionMenu, ActionMenuTrigger } from "@/components/ui/action-menu";
import { Button } from "@/components/ui/button";
import { DataTable } from "@/components/ui/data-table";
import { Input, Select } from "@/components/ui/form-controls";
import { Modal } from "@/components/ui/modal";
import { Pagination } from "@/components/ui/pagination";
import { tableStyles } from "@/components/ui/styles";
import { ClassActionModal, SessionTargetModal, type ClassAction } from "./class-action-modals";
import { ClassDetailModal, ClassFormModal, classColumns, classError, classInput, patternLabels, shiftLabels, statusLabels, type ClassCreateInput, type ClassInput, type ClassStatus, type CourseOption, type EnglishClass, type ListedEnglishClass, type ListResult } from "./class-ui";

type Query = { q: string; course_id: string; status: ClassStatus | ""; sort_by: "name" | "created_at"; limit: number; offset: number };

const statusBadgeClass: Record<ClassStatus, string> = {
  cancelled: "bg-red-100 text-red-800",
  pending: "bg-amber-100 text-amber-800",
  ongoing: "bg-green-100 text-green-800",
  completed: "bg-slate-100 text-slate-600",
};
type ModalKind = "form" | "details" | "target" | ClassAction;
type DialogState = { kind: ModalKind; id?: string; item?: EnglishClass; loading?: boolean; error?: string };

function ClassCapacity({ item }: { item: ListedEnglishClass }) {
  const current = Number.isFinite(item.active_students) && item.active_students >= 0 ? item.active_students : null;
  const maximum = Number.isFinite(item.max_students) && item.max_students > 0 ? item.max_students : null;
  const minimum = Number.isFinite(item.min_students) && item.min_students >= 0 ? item.min_students : null;
  const hasRatio = current !== null && maximum !== null;
  const percent = hasRatio ? Math.min(100, Math.max(0, current / maximum * 100)) : 0;
  const fillClass = !hasRatio || minimum === null ? "bg-pororo-ink/30"
    : current < minimum ? "bg-pororo-accent" : "bg-pororo-active";
  const minimumText = minimum === null ? "chưa có dữ liệu tối thiểu"
    : current !== null && current < minimum ? `chưa đạt tối thiểu ${minimum}` : `tối thiểu ${minimum}`;

  return <>
    <p className="font-semibold tabular-nums">{current ?? "—"}/{maximum ?? "—"}</p>
    <div role="progressbar" aria-label={`Độ đầy lớp ${item.name}`} aria-valuemin={0} aria-valuemax={100}
      aria-valuenow={hasRatio ? percent : undefined}
      aria-valuetext={hasRatio ? `${current}/${maximum} học viên, ${minimumText}` : "Chưa đủ dữ liệu để tính độ đầy lớp"}
      className="my-0.5 h-1.5 w-16 overflow-hidden rounded-full bg-pororo-border/50">
      <div className={`h-full rounded-full ${fillClass}`} style={{ width: `${percent}%` }} />
    </div>
    <p className="whitespace-nowrap text-xs text-pororo-ink/70">Tối thiểu {minimum ?? "—"}</p>
  </>;
}

export default function ClassManager({ token }: { token: string }) {
  const [classes, setClasses] = useState<ListedEnglishClass[]>([]);
  const [total, setTotal] = useState(0);
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState<Query>({ q: "", course_id: "", status: "", sort_by: "created_at", limit: 10, offset: 0 });
  const [revision, setRevision] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [courses, setCourses] = useState<CourseOption[]>([]);
  const [coursesLoading, setCoursesLoading] = useState(true);
  const [coursesError, setCoursesError] = useState("");
  const [coursesRevision, setCoursesRevision] = useState(0);
  const [modal, setModal] = useState<DialogState | null>(null);
  const [menu, setMenu] = useState<{ item: EnglishClass; anchor: HTMLButtonElement } | null>(null);
  const [toast, setToast] = useState("");
  const detailController = useRef<AbortController | null>(null);
  const closeMenu = useCallback(() => setMenu(null), []);

  useEffect(() => {
    const controller = new AbortController();
    let redirected = false;
    const params = new URLSearchParams({ q: query.q, sort_by: query.sort_by, sort_order: query.sort_by === "name" ? "asc" : "desc", limit: String(query.limit), offset: String(query.offset) });
    if (query.course_id) params.set("course_id", query.course_id);
    if (query.status) params.set("status", query.status);
    adminRequest<ListResult<ListedEnglishClass>>(token, `/classes?${params}`, { signal: controller.signal })
      .then((data) => {
        if (controller.signal.aborted) return;
        if (query.offset > 0 && query.offset >= data.total) {
          redirected = true;
          setQuery((current) => ({ ...current, offset: Math.max(0, Math.ceil(data.total / current.limit) - 1) * current.limit }));
          return;
        }
        setClasses(data.items); setTotal(data.total); setError("");
      })
      .catch((error) => { if (!controller.signal.aborted) { setClasses([]); setTotal(0); setError(classError(error)); } })
      .finally(() => { if (!controller.signal.aborted && !redirected) setLoading(false); });
    return () => controller.abort();
  }, [token, query, revision]);
  useEffect(() => {
    const controller = new AbortController();
    loadAdminOptions<CourseOption>(token, "/courses", controller.signal)
      .then((data) => { if (!controller.signal.aborted) { setCourses(data); setCoursesError(""); } })
      .catch((error) => { if (!controller.signal.aborted) setCoursesError(classError(error)); })
      .finally(() => { if (!controller.signal.aborted) setCoursesLoading(false); });
    return () => controller.abort();
  }, [token, coursesRevision]);
  useEffect(() => {
    const value = search.trim();
    if (value === query.q) return;
    const timer = window.setTimeout(() => {
      setLoading(true); setError(""); setQuery((current) => ({ ...current, q: value, offset: 0 }));
    }, 350);
    return () => window.clearTimeout(timer);
  }, [search, query.q]);
  useEffect(() => () => detailController.current?.abort(), []);
  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(""), 5000);
    return () => window.clearTimeout(timer);
  }, [toast]);

  function changeQuery(change: Partial<Query>) {
    const term = search.trim();
    const next = { ...query, ...change, q: term, ...(term !== query.q ? { offset: 0 } : {}) };
    if (JSON.stringify(next) === JSON.stringify(query)) return;
    setMenu(null); setLoading(true); setError(""); setQuery(next);
  }
  function refresh(resetPage = false) {
    setLoading(true); setError("");
    if (resetPage) setQuery((current) => ({ ...current, offset: 0 }));
    setRevision((value) => value + 1);
  }
  function closeModal() { detailController.current?.abort(); setModal(null); }
  async function open(kind: ModalKind, row: EnglishClass) {
    setMenu(null); detailController.current?.abort();
    const controller = new AbortController(); detailController.current = controller;
    setModal({ kind, id: row.id, loading: true });
    try {
      const item = await adminRequest<EnglishClass>(token, `/classes/${row.id}`, { signal: controller.signal });
      if (controller.signal.aborted) return;
      if (kind !== "details" && ["completed", "cancelled"].includes(item.status)) throw new Error("Lớp đã kết thúc chỉ được xem chi tiết. Hãy tải lại danh sách.");
      if ((kind === "cancel" || kind === "start") && item.status !== "pending") throw new Error("Thao tác này chỉ áp dụng cho lớp Chờ mở. Hãy tải lại danh sách.");
      if (kind === "complete" && item.status !== "ongoing") throw new Error("Chỉ lớp Đang học mới được hoàn thành.");
      if (kind === "target" && item.total_sessions_snapshot !== null) throw new Error("Lớp đã có chỉ tiêu cố định. Hãy tải lại danh sách.");
      setModal({ kind, id: row.id, item });
    } catch (error) { if (!controller.signal.aborted) setModal({ kind, id: row.id, error: classError(error) }); }
  }
  async function save(data: ClassInput | ClassCreateInput) {
    const editing = Boolean(modal?.item);
    await adminRequest<EnglishClass>(token, editing ? `/classes/${modal!.item!.id}` : "/classes", { method: editing ? "PUT" : "POST", body: JSON.stringify(data) });
    setModal(null); setToast(editing ? "Cập nhật lớp học thành công." : "Tạo lớp học Chờ mở thành công."); refresh(!editing);
  }
  async function confirm(item: EnglishClass, action: ClassAction, confirmationToken?: string) {
    if (action === "cancel") await adminRequest<void>(token, `/classes/${item.id}/cancel`, { method: "POST", body: JSON.stringify({ reason: confirmationToken }) });
    else {
      // PUT requires the full record; refresh it so a transition preserves other edits.
      const latest = await adminRequest<EnglishClass>(token, `/classes/${item.id}`);
      if (action === "start" && latest.status !== "pending") throw new Error("Chỉ lớp đang Chờ mở mới được khai giảng.");
      if (action === "complete" && latest.status !== "ongoing") throw new Error("Trạng thái lớp đã thay đổi; hãy tải lại danh sách.");
      const params = new URLSearchParams();
      if (action === "start") params.set("action", "start");
      if (action === "complete" && confirmationToken) params.set("missing_final_scores_token", confirmationToken);
      await adminRequest<EnglishClass>(token, `/classes/${item.id}${params.size ? `?${params}` : ""}`, { method: "PUT", body: JSON.stringify({ ...classInput(latest), status: action === "start" ? "ongoing" : "completed" }) });
    }
    setModal(null); setToast(action === "cancel" ? "Đã hủy lớp học, lịch sử được giữ nguyên." : action === "start" ? "Khai giảng lớp học thành công." : "Hoàn thành lớp học thành công."); refresh();
  }
  const filterCourses = [...courses];
  for (const item of classes) if (!filterCourses.some((course) => course.id === item.course_id)) filterCourses.push({ id: item.course_id, name: `${item.course_name} (đã xóa)`, status: "inactive" });
  const actions = menu ? [
    { id: "details", label: "Xem chi tiết", onSelect: () => void open("details", menu.item) },
    ...(["pending", "ongoing"].includes(menu.item.status) ? [{ id: "edit", label: "Chỉnh sửa", onSelect: () => void open("form", menu.item) }] : []),
    ...(menu.item.status === "pending" ? [{ id: "start", label: "Khai giảng lớp", onSelect: () => void open("start", menu.item) }] : []),
    ...(menu.item.status === "ongoing" ? [{ id: "complete", label: "Hoàn thành lớp", onSelect: () => void open("complete", menu.item) }] : []),
    ...(["pending", "ongoing"].includes(menu.item.status) && menu.item.total_sessions_snapshot === null ? [{ id: "target", label: "Bổ sung chỉ tiêu", onSelect: () => void open("target", menu.item) }] : []),
    ...(menu.item.status === "pending" ? [{ id: "cancel", label: "Hủy lớp", danger: true, onSelect: () => void open("cancel", menu.item) }] : []),
  ] : [];

  return <section className="space-y-6 text-pororo-ink">
    <div className="flex flex-wrap items-center justify-between gap-4">
      <div><h2 className="text-2xl font-extrabold sm:text-[28px]">Quản lý lớp học</h2><p className="mt-2 text-sm text-pororo-ink/75">Theo dõi và quản lý các lớp học tại trung tâm.</p></div>
      <Button disabled={coursesLoading || Boolean(coursesError)} onClick={() => setModal({ kind: "form" })}><span aria-hidden="true" className="mr-2 text-lg leading-none">+</span>Thêm lớp học</Button>
    </div>
    {coursesError && <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">Không tải được lựa chọn khóa học: {coursesError} <Button variant="secondary" onClick={() => { setCoursesLoading(true); setCoursesRevision((value) => value + 1); }}>Thử lại</Button></div>}
    <section aria-label="Danh sách lớp học" aria-busy={loading} className="rounded-2xl border border-pororo-border bg-white">
      <div className="grid grid-cols-1 items-end gap-4 border-b border-pororo-border p-4 sm:grid-cols-2 sm:p-5 xl:grid-cols-[minmax(0,1.25fr)_minmax(0,1.05fr)_minmax(0,0.9fr)_minmax(0,0.9fr)]">
          <div className="relative min-w-0">
            <label htmlFor="class-search" className="sr-only">Tìm mã hoặc tên lớp học</label>
            <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" className="pointer-events-none absolute left-3.5 top-3 h-5 w-5 stroke-current text-pororo-ink/65" strokeWidth="1.8" strokeLinecap="round"><circle cx="10.5" cy="10.5" r="6.5" /><path d="m16 16 4 4" /></svg>
            <Input id="class-search" name="class-search" autoComplete="off" maxLength={150} value={search} placeholder="Tìm mã hoặc tên lớp học…" className="pl-11" onChange={(event) => { setSearch(event.target.value); setMenu(null); }} />
          </div>
          <label className="min-w-0 space-y-2 text-sm font-semibold"><span className="block">Khóa học</span>
            <Select aria-label="Lọc khóa học" value={query.course_id} disabled={coursesLoading} onChange={(event) => changeQuery({ course_id: event.target.value, offset: 0 })}>
              <option value="">{coursesLoading ? "Đang tải khóa học..." : "Tất cả khóa học"}</option>{filterCourses.map((course) => <option key={course.id} value={course.id}>{course.name}</option>)}
            </Select>
          </label>
          <label className="min-w-0 space-y-2 text-sm font-semibold"><span className="block">Trạng thái</span>
            <Select aria-label="Lọc trạng thái" value={query.status} onChange={(event) => changeQuery({ status: event.target.value as Query["status"], offset: 0 })}>
              <option value="">Tất cả</option>{Object.entries(statusLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </Select>
          </label>
          <label className="min-w-0 space-y-2 text-sm font-semibold"><span className="block">Sắp xếp theo</span>
            <Select aria-label="Sắp xếp theo" value={query.sort_by} onChange={(event) => changeQuery({ sort_by: event.target.value as Query["sort_by"], offset: 0 })}>
              <option value="created_at">Ngày tạo</option><option value="name">Tên lớp</option>
            </Select>
          </label>
      </div>
      <DataTable caption="Danh sách lớp học" columns={classColumns}>
        {!loading && !error && classes.map((item, index) => <tr key={item.id} className={`${tableStyles.row} [&>td]:align-middle`}>
          <td className={`${tableStyles.indexCell} lg:py-2.5`}>{query.offset + index + 1}</td>
          <td className={`${tableStyles.cell} lg:py-2.5`}><p className="break-words font-semibold">{item.name}</p><p className="mt-1 whitespace-nowrap text-xs text-pororo-ink/70 lg:mt-0.5">{patternLabels[item.study_pattern]} · {shiftLabels[item.shift_code]}</p></td>
          <td className={`${tableStyles.cell} break-words lg:py-2.5`}>{item.course_name}</td>
          <td className={`${tableStyles.cell} lg:py-2`}><ClassCapacity item={item} /></td>
          <td className={`${tableStyles.numberCell} lg:py-2.5`}>{item.total_sessions_snapshot ?? <span className="whitespace-nowrap text-xs text-pororo-ink/70">Chưa chốt</span>}</td>
          <td className={`${tableStyles.cell} lg:py-2.5`}><span className={`inline-flex items-center whitespace-nowrap rounded-full px-3 py-1 text-xs font-semibold ${statusBadgeClass[item.status]}`}>{statusLabels[item.status]}</span></td>
          <td className={`${tableStyles.actionCell} lg:py-2.5`}><ActionMenuTrigger aria-label={`Thao tác ${item.name}`} aria-expanded={menu?.item.id === item.id} aria-controls={menu?.item.id === item.id ? "class-row-actions" : undefined} onClick={(event) => setMenu(menu?.item.id === item.id ? null : { item, anchor: event.currentTarget })} /></td>
        </tr>)}
        {(loading || error || classes.length === 0) && <tr><td colSpan={classColumns.length} className="px-5 py-16 text-center">
          {loading ? <p role="status">Đang tải lớp học...</p> : error ? <><p role="alert" className="mb-4 text-red-700">{error}</p><Button variant="secondary" onClick={() => refresh()}>Thử lại</Button></> : <><p className="font-semibold">Không tìm thấy lớp học phù hợp.</p><p className="mt-2 text-pororo-ink/70">Thử tìm tên lớp hoặc chọn bộ lọc khác.</p></>}
        </td></tr>}
      </DataTable>
      <Pagination page={Math.floor(query.offset / query.limit) + 1} pageSize={query.limit} total={total} itemCount={classes.length} loading={loading} disabled={loading || Boolean(error)} ariaLabel="Phân trang lớp học" onPageChange={(page) => changeQuery({ offset: (page - 1) * query.limit })} onPageSizeChange={(limit) => changeQuery({ limit, offset: 0 })} />
    </section>
    {menu && <ActionMenu id="class-row-actions" ariaLabel={`Thao tác ${menu.item.name}`} anchor={menu.anchor} items={actions} onClose={closeMenu} />}
    {modal && (modal.loading || modal.error) ? <Modal title={modal.kind === "details" ? "Chi tiết lớp học" : "Thông tin lớp học"} onClose={closeModal} footer={<Button variant="secondary" onClick={closeModal}>Đóng</Button>}>
      {modal.loading ? <p role="status">Đang tải thông tin lớp học...</p> : <p role="alert" className="text-sm text-red-700">{modal.error}</p>}
    </Modal> : modal?.kind === "form" ? <ClassFormModal key={modal.id ?? "new"} item={modal.item} courses={courses} onClose={closeModal} onSubmit={save} /> : modal?.item && <>
      {modal.kind === "details" && <ClassDetailModal token={token} item={modal.item} onClose={closeModal} />}
      {modal.kind === "target" && <SessionTargetModal token={token} item={modal.item} onClose={closeModal} onSubmit={async (total_sessions) => {
        await adminRequest<EnglishClass>(token, `/classes/${modal.item!.id}/session-target`, { method: "PATCH", body: JSON.stringify({ total_sessions }) });
        setModal(null); setToast("Bổ sung chỉ tiêu số buổi thành công."); refresh();
      }} />}
      {(modal.kind === "start" || modal.kind === "complete" || modal.kind === "cancel") && <ClassActionModal token={token} item={modal.item} action={modal.kind} onClose={closeModal} onConfirm={(confirmationToken) => confirm(modal.item!, modal.kind as ClassAction, confirmationToken)} />}
    </>}
    {toast && <div role="status" className="pointer-events-none fixed bottom-5 right-5 z-[70] max-w-[calc(100vw-2.5rem)] rounded-xl border border-pororo-border bg-white px-5 py-3 text-sm font-semibold shadow-lg">{toast}</div>}
  </section>;
}
