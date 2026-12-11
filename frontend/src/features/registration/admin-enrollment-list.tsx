"use client";

import { useEffect, useId, useRef, useState, type Dispatch, type SetStateAction } from "react";
import { ActionMenu, ActionMenuTrigger } from "@/components/ui/action-menu";
import { Button } from "@/components/ui/button";
import { DataTable, type DataTableColumn } from "@/components/ui/data-table";
import { Input, Select } from "@/components/ui/form-controls";
import { ConfirmDialog, Modal } from "@/components/ui/modal";
import { Pagination } from "@/components/ui/pagination";
import { tableStyles } from "@/components/ui/styles";
import { AccountAvatar, dateLabel } from "@/features/admin/account-ui";
import { statusLabels as classLabels } from "@/features/admin/class-ui";
import { apiRequest, ApiError, loadApiOptions } from "@/lib/api/admin-api";
import { DropoutBadge } from "@/features/learning-results/result-ui";
import { registrationError } from "./registration-request-dialog";
import type { Enrollment, RegistrationClassOption } from "./registration-types";

export type EnrollmentView = { q: string; courseId: string; classId: string; status: "" | "active" | "cancelled"; page: number; limit: number };
const columns: DataTableColumn[] = [
  { key: "index", label: "STT", className: "w-[5%] text-center whitespace-nowrap text-pororo-ink!" },
  { key: "student", label: "Học viên", className: "min-w-48 text-pororo-ink!" },
  { key: "course", label: "Khóa học", className: "min-w-40 text-pororo-ink!" },
  { key: "class", label: "Lớp học", className: "whitespace-nowrap text-pororo-ink!" },
  { key: "date", label: "Ngày ghi danh", className: "w-[15%] whitespace-nowrap text-pororo-ink!" },
  { key: "status", label: "Trạng thái", className: "w-[20%] whitespace-nowrap text-pororo-ink!" },
  { key: "actions", label: "Thao tác", className: "w-[10%] text-center whitespace-nowrap text-pororo-ink!" },
];
const cell = `${tableStyles.cell} align-middle lg:py-3`;
const errorClass = "rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800";

function EnrollmentBadge({ status }: { status: Enrollment["status"] }) {
  return <span className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-3 py-1 text-xs font-semibold ${status === "active" ? "bg-green-100 text-green-800" : "bg-red-100 text-red-800"}`}>
    <span aria-hidden="true" className="h-1.5 w-1.5 shrink-0 rounded-full bg-current" />{status === "active" ? "Đang ghi danh" : "Đã hủy ghi danh"}
  </span>;
}

function EnrollmentDialog({ token, enrollment, initialMode, classInfo: suppliedClassInfo, role, onClose, onReload, onSuccess }: {
  token: string; enrollment: Enrollment; initialMode: "detail" | "cancel"; classInfo: RegistrationClassOption | undefined;
  role: "admin" | "consultant";
  onClose: () => void; onReload: () => void; onSuccess: () => void;
}) {
  const [mode, setMode] = useState(initialMode);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [unavailable, setUnavailable] = useState(false);
  const submitting = useRef(false);
  const mounted = useRef(false);
  const [classRevision, setClassRevision] = useState(0);
  const [classDetail, setClassDetail] = useState<{ revision: number; item: RegistrationClassOption | null; error: string } | null>(null);
  const needsClassDetail = role === "consultant" && initialMode === "detail" && (!suppliedClassInfo?.course_name || !suppliedClassInfo.status);
  const currentClassDetail = classDetail?.revision === classRevision ? classDetail : null;
  const classLoading = needsClassDetail && !currentClassDetail;
  const classInfo = currentClassDetail?.item ?? suppliedClassInfo;
  useEffect(() => { mounted.current = true; return () => { mounted.current = false; }; }, []);
  useEffect(() => {
    if (!needsClassDetail) return;
    const controller = new AbortController();
    apiRequest<{ requested_class: RegistrationClassOption | null }>(token, `/staff/registration-requests/${enrollment.request_id}`, { signal: controller.signal })
      .then((detail) => {
        if (controller.signal.aborted) return;
        // Legacy transfers may enroll a different class; never use the requested class as its metadata.
        const item = detail.requested_class?.id === enrollment.class_id ? detail.requested_class : null;
        setClassDetail({ revision: classRevision, item, error: "" });
      }).catch((failure) => { if (!controller.signal.aborted) setClassDetail({ revision: classRevision, item: null, error: registrationError(failure) }); });
    return () => controller.abort();
  }, [token, enrollment.request_id, enrollment.class_id, needsClassDetail, classRevision]);

  async function cancel() {
    if (submitting.current || unavailable || enrollment.status !== "active") return;
    submitting.current = true; setSaving(true); setError("");
    try {
      await apiRequest(token, `/staff/enrollments/${enrollment.id}/cancel`, { method: "POST" });
      if (mounted.current) onSuccess();
    } catch (failure) {
      if (!mounted.current) return;
      setError(registrationError(failure));
      if (failure instanceof ApiError && (failure.status === 409 || failure.status === 404)) {
        setUnavailable(true); onReload();
      }
    } finally { submitting.current = false; if (mounted.current) setSaving(false); }
  }
  function close() { if (!submitting.current) onClose(); }
  const student = <div className="flex items-center gap-3"><AccountAvatar name={enrollment.student_name} /><div className="min-w-0"><p className="break-words font-bold">{enrollment.student_name}</p><p className="mt-1 break-all text-xs text-pororo-ink/75">{enrollment.student_email}</p></div></div>;

  if (mode === "cancel") return <ConfirmDialog title="Hủy ghi danh" size="compact" busy={saving} cancelLabel="Quay lại"
    confirmLabel={saving ? "Đang hủy…" : "Xác nhận hủy ghi danh"} confirmDisabled={unavailable || enrollment.status !== "active"}
    onClose={() => { if (!submitting.current) { if (initialMode === "detail") setMode("detail"); else onClose(); } }} onConfirm={cancel}>
    <div className="space-y-4 text-sm">
      {student}<p>Lớp ghi danh: <strong>{enrollment.class_name}</strong></p><EnrollmentBadge status={enrollment.status} />
      <p className="rounded-lg border border-red-200 bg-red-50 p-3 text-red-800">Học viên sẽ không còn thuộc danh sách ghi danh đang hiệu lực và không được tính vào sĩ số ghi danh hiện tại của lớp.</p>
      <p className="text-pororo-ink/75">Yêu cầu đăng ký đã phê duyệt và lịch sử vẫn được giữ nguyên. Thao tác này không hủy các buổi học, phân công giáo viên hoặc lịch học của lớp.</p>
      {unavailable && <p className="text-pororo-ink/75">Thông tin phía trên có thể đã thay đổi. Danh sách đã được yêu cầu tải lại; hãy quay lại và đóng chi tiết để kiểm tra dữ liệu mới.</p>}
      {error && <p role="alert" className={errorClass}>{error}</p>}
    </div>
  </ConfirmDialog>;

  return <Modal title="Chi tiết ghi danh" onClose={close} footer={<div className="flex w-full flex-wrap justify-end gap-3">
    <Button variant="secondary" onClick={close}>Đóng</Button>
    {enrollment.status === "active" && <Button variant="danger" disabled={unavailable} onClick={() => setMode("cancel")}>Hủy ghi danh</Button>}
  </div>}>
    <div className="space-y-5 text-sm">
      {student}<EnrollmentBadge status={enrollment.status} />
      <dl className="grid gap-4 sm:grid-cols-2">
        <div><dt className="text-xs text-pororo-ink/75">Lớp ghi danh thực tế</dt><dd className="mt-1 break-words font-semibold">{enrollment.class_name}</dd></div>
        <div><dt className="text-xs text-pororo-ink/75">Khóa học</dt><dd className="mt-1 break-words">{classLoading ? "Đang tải thông tin lớp…" : classInfo?.course_name ?? "Chưa tải được thông tin lớp"}</dd></div>
        <div><dt className="text-xs text-pororo-ink/75">Ngày ghi danh</dt><dd className="mt-1 tabular-nums">{enrollment.enrolled_at ? dateLabel(enrollment.enrolled_at) : "Chưa có dữ liệu"}</dd></div>
        <div><dt className="text-xs text-pororo-ink/75">Trạng thái lớp hiện tại</dt><dd className="mt-1">{classInfo?.status ? classLabels[classInfo.status] : classLoading ? "Đang tải thông tin lớp…" : "Chưa tải được thông tin lớp"}</dd></div>
        {enrollment.cancelled_at && <div className="sm:col-span-2"><dt className="text-xs text-pororo-ink/75">Thời điểm hủy ghi danh</dt><dd className="mt-1 tabular-nums">{new Intl.DateTimeFormat("vi-VN", { dateStyle: "short", timeStyle: "short", timeZone: "Asia/Ho_Chi_Minh" }).format(new Date(enrollment.cancelled_at))}</dd></div>}
      </dl>
      {needsClassDetail && currentClassDetail?.error && <div role="alert" className={errorClass}>{currentClassDetail.error} <Button variant="secondary" onClick={() => setClassRevision((value) => value + 1)}>Thử tải lại thông tin lớp</Button></div>}
      {needsClassDetail && currentClassDetail && !currentClassDetail.item && !currentClassDetail.error && <p className="text-xs text-pororo-ink/75">Lớp ghi danh khác lớp yêu cầu ban đầu theo lịch sử cũ. Dữ liệu hiện có chưa cung cấp đủ thông tin khóa học và trạng thái của lớp ghi danh này.</p>}
      <p className="text-xs text-pororo-ink/75">Trạng thái ghi danh độc lập với trạng thái yêu cầu đăng ký. Hủy ghi danh không chuyển yêu cầu đã phê duyệt thành Đã từ chối.</p>
      {unavailable && <p className="text-pororo-ink/75">Dữ liệu đã thay đổi hoặc ghi danh không còn khả dụng. Hãy đóng chi tiết để kiểm tra danh sách vừa được tải lại.</p>}
      {error && <p role="alert" className={errorClass}>{error}</p>}
    </div>
  </Modal>;
}

export default function AdminEnrollmentList({ token, view, setView, search, setSearch, classes, classLoading, role = "admin" }: {
  token: string; view: EnrollmentView; setView: Dispatch<SetStateAction<EnrollmentView>>;
  search: string; setSearch: Dispatch<SetStateAction<string>>; classes: RegistrationClassOption[]; classLoading: boolean;
  role?: "admin" | "consultant";
}) {
  const [items, setItems] = useState<Enrollment[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);
  const [toast, setToast] = useState("");
  const [dialog, setDialog] = useState<{ item: Enrollment; mode: "detail" | "cancel" } | null>(null);
  const [menu, setMenu] = useState<{ item: Enrollment; anchor: HTMLButtonElement } | null>(null);
  const menuId = useId();

  useEffect(() => {
    if (search.trim() !== view.q || (view.courseId && classLoading)) return;
    const controller = new AbortController();
    let redirected = false;
    const params = new URLSearchParams({ q: view.q, limit: String(view.limit), offset: String((view.page - 1) * view.limit) });
    if (view.classId) params.set("class_id", view.classId);
    if (view.status) params.set("status", view.status);
    // The existing API filters by class. Merge the course's classes before paginating.
    const request = view.courseId && !view.classId
      ? Promise.all(classes.filter((item) => item.course_id === view.courseId).map((item) => {
        const filters = new URLSearchParams({ q: view.q, class_id: item.id });
        if (view.status) filters.set("status", view.status);
        return loadApiOptions<Enrollment>(token, `/staff/enrollments?${filters}`, controller.signal);
      })).then((pages) => {
        const all = pages.flat().sort((a, b) => Date.parse(b.enrolled_at) - Date.parse(a.enrolled_at) || a.id.localeCompare(b.id));
        const offset = (view.page - 1) * view.limit;
        return { items: all.slice(offset, offset + view.limit), total: all.length };
      })
      : apiRequest<{ items: Enrollment[]; total: number }>(token, `/staff/enrollments?${params}`, { signal: controller.signal });
    request.then((data) => {
      if (controller.signal.aborted) return;
      const lastPage = Math.max(1, Math.ceil(data.total / view.limit));
      if (view.page > lastPage) { redirected = true; setView((current) => ({ ...current, page: lastPage })); return; }
      setItems(data.items); setTotal(data.total); setError("");
    }).catch((failure) => {
      if (!controller.signal.aborted) { setItems([]); setTotal(0); setError(registrationError(failure)); }
    }).finally(() => { if (!controller.signal.aborted && !redirected) setLoading(false); });
    return () => controller.abort();
  }, [token, search, view, revision, setView, classes, classLoading]);
  useEffect(() => {
    const q = search.trim();
    if (q === view.q) return;
    const timer = window.setTimeout(() => { setLoading(true); setMenu(null); setView((current) => ({ ...current, q, page: 1 })); }, 350);
    return () => window.clearTimeout(timer);
  }, [search, view.q, setView]);
  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(""), 5000);
    return () => window.clearTimeout(timer);
  }, [toast]);

  function reload() { setLoading(true); setMenu(null); setRevision((value) => value + 1); }
  function changeView(change: Partial<EnrollmentView>) {
    setLoading(true); setError(""); setMenu(null);
    setView((current) => ({ ...current, ...change, q: search.trim(), ...(search.trim() !== current.q ? { page: 1 } : {}) }));
  }
  function open(item: Enrollment, mode: "detail" | "cancel") { setMenu(null); setDialog({ item, mode }); }
  const selected = dialog ? items.find((item) => item.id === dialog.item.id) ?? dialog.item : null;
  const offset = (view.page - 1) * view.limit;
  const courses = new Map(classes.filter((item) => item.course_id && item.course_name).map((item) => [item.course_id!, item.course_name!]));
  const classOptions = new Map(classes.filter((item) => !view.courseId || item.course_id === view.courseId).map((item) => [item.id, item.name]));
  if (role === "consultant") {
    items.forEach((item) => { if (!view.courseId || classes.some((option) => option.id === item.class_id && option.course_id === view.courseId)) classOptions.set(item.class_id, item.class_name); });
    if (view.classId && !classOptions.has(view.classId)) classOptions.set(view.classId, `Mã lớp ${view.classId}`);
  }
  const emptyText = view.q || view.courseId || view.classId || view.status ? "Không tìm thấy ghi danh phù hợp với tìm kiếm và bộ lọc." : "Chưa có học viên được ghi danh.";

  return <section className="min-w-0 space-y-4 text-pororo-ink" aria-busy={loading}>
    <div className="grid items-end gap-3 sm:grid-cols-2 xl:grid-cols-4">
      <div className="relative min-w-0 sm:col-span-2 xl:col-span-1">
        <label htmlFor="enrollment-search" className="sr-only">Tìm tên học viên, email</label>
        <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" className="pointer-events-none absolute left-3.5 top-3 h-5 w-5 text-pororo-ink/65"><circle cx="10.5" cy="10.5" r="6.5" /><path d="m16 16 4 4" /></svg>
        <Input id="enrollment-search" name="enrollment-search" autoComplete="off" maxLength={150} className="pl-11" placeholder="Tìm tên học viên, email…" value={search} onChange={(event) => setSearch(event.target.value)} />
      </div>
      <label className="min-w-0 space-y-1 text-sm font-semibold">Khóa học<Select name="enrollment-course" disabled={classLoading} value={view.courseId} onChange={(event) => changeView({ courseId: event.target.value, classId: "", page: 1 })}>
        <option value="">Tất cả khóa học</option>{Array.from(courses, ([id, name]) => <option key={id} value={id}>{name}</option>)}
      </Select></label>
      <label className="min-w-0 space-y-1 text-sm font-semibold">Lớp học<Select name="enrollment-class" disabled={classLoading} value={view.classId} onChange={(event) => changeView({ classId: event.target.value, page: 1 })}>
        <option value="">{classLoading ? "Đang tải lớp…" : "Tất cả lớp"}</option>{Array.from(classOptions, ([id, name]) => <option key={id} value={id}>{name}</option>)}
      </Select></label>
      <label className="min-w-0 space-y-1 text-sm font-semibold">Trạng thái<Select name="enrollment-status" value={view.status} onChange={(event) => changeView({ status: event.target.value as EnrollmentView["status"], page: 1 })}>
        <option value="">Tất cả trạng thái</option><option value="active">Đang ghi danh</option><option value="cancelled">Đã hủy ghi danh</option>
      </Select></label>
    </div>
    {toast && <p role="status" aria-live="polite" className="rounded-lg bg-green-50 p-3 text-sm text-green-800">{toast}</p>}
    <div className="overflow-hidden rounded-xl border border-pororo-border">
      <p className="px-4 py-2 text-xs text-pororo-ink/75 sm:hidden">Vuốt ngang để xem đầy đủ thông tin và thao tác.</p>
      <DataTable caption="Danh sách ghi danh chính thức của học viên" columns={columns} scrollLabel="Bảng ghi danh có thể cuộn ngang">
        {loading ? <tr><td colSpan={columns.length} role="status" className="p-6 text-center">Đang tải danh sách ghi danh…</td></tr>
          : error ? <tr><td colSpan={columns.length} className="p-6 text-center"><p role="alert" className="mb-3 text-red-800">{error}</p><Button variant="secondary" onClick={reload}>Thử tải lại</Button></td></tr>
          : !items.length ? <tr><td colSpan={columns.length} className="p-6 text-center">{emptyText}</td></tr>
          : items.map((item, index) => <tr key={item.id} className={tableStyles.row}>
            <td className={`${tableStyles.indexCell} align-middle tabular-nums lg:py-3`}>{offset + index + 1}</td>
            <td className={cell}><div className="flex min-w-44 items-center gap-2"><AccountAvatar name={item.student_name} /><div className="min-w-0"><p className="max-w-60 wrap-anywhere font-semibold">{item.student_name}</p><p className="max-w-60 truncate text-xs text-pororo-ink/75" title={item.student_email}>{item.student_email}</p></div></div></td>
            <td className={cell}><p className="max-w-64 wrap-anywhere">{classes.find((option) => option.id === item.class_id)?.course_name ?? "Chưa có thông tin khóa"}</p></td>
            <td className={`${cell} whitespace-nowrap`}>{item.class_name}</td>
            <td className={`${cell} whitespace-nowrap tabular-nums`}>{item.enrolled_at ? dateLabel(item.enrolled_at) : "Chưa có dữ liệu"}</td>
            <td className={cell}><EnrollmentBadge status={item.status} /><DropoutBadge droppedOut={item.is_dropped_out} /></td>
            <td className={`${tableStyles.actionCell} align-middle lg:py-3`}><div className="flex items-center justify-center gap-2 whitespace-nowrap"><Button variant="secondary" onClick={() => open(item, "detail")}>Chi tiết</Button><ActionMenuTrigger className="border border-pororo-border" aria-label={`Thao tác ghi danh của ${item.student_name}`} aria-expanded={menu?.item.id === item.id} aria-controls={menu?.item.id === item.id ? menuId : undefined} onClick={(event) => setMenu(menu?.item.id === item.id ? null : { item, anchor: event.currentTarget })} /></div></td>
          </tr>)}
      </DataTable>
      <Pagination page={view.page} pageSize={view.limit} total={total} itemCount={items.length} loading={loading} disabled={loading || Boolean(error) || Boolean(dialog)} ariaLabel="Phân trang danh sách ghi danh"
        onPageChange={(page) => changeView({ page })} onPageSizeChange={(limit) => changeView({ limit, page: 1 })} />
    </div>
    {menu && <ActionMenu id={menuId} ariaLabel="Thao tác ghi danh" anchor={menu.anchor} onClose={() => setMenu(null)} items={[
      { id: "detail", label: "Xem chi tiết", onSelect: () => open(menu.item, "detail") },
      ...(menu.item.status === "active" ? [{ id: "cancel", label: "Hủy ghi danh", danger: true, onSelect: () => open(menu.item, "cancel") }] : []),
    ]} />}
    {dialog && selected && <EnrollmentDialog key={selected.id} token={token} role={role} enrollment={selected} initialMode={dialog.mode} classInfo={classes.find((item) => item.id === selected.class_id)} onClose={() => setDialog(null)} onReload={reload}
      onSuccess={() => { setDialog(null); setToast("Hủy ghi danh thành công"); reload(); }} />}
  </section>;
}
