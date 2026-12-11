"use client";

import { useEffect, useId, useRef, useState, type FormEvent } from "react";
import { ActionMenu, ActionMenuTrigger } from "@/components/ui/action-menu";
import { Button } from "@/components/ui/button";
import { DataTable, type DataTableColumn } from "@/components/ui/data-table";
import { Input, Select, Textarea } from "@/components/ui/form-controls";
import { FormField } from "@/components/ui/form-field";
import { Modal } from "@/components/ui/modal";
import { Pagination } from "@/components/ui/pagination";
import { tableStyles, focusRing } from "@/components/ui/styles";
import { AccountAvatar } from "@/features/admin/account-ui";
import { DemandAssignmentDialog } from "@/features/registration/demand-assignment-dialog";
import { DemandActionDialog } from "@/features/registration/demand-action-dialog";
import { registrationError } from "@/features/registration/registration-request-dialog";
import type { RegistrationRequest } from "@/features/registration/registration-types";
import { formatDateTime } from "@/features/scheduling/schedule-utils";
import { apiRequest } from "@/lib/api/admin-api";
import { reservationLabels, type CourseReservation } from "./reservation-types";
import { ReservationBadge } from "./student-reservation";

type Action = "detail" | "approve" | "reject" | "resume" | "preferences" | "close";
const actionLabels: Record<Action, string> = { detail: "Xem chi tiết", approve: "Phê duyệt bảo lưu", reject: "Từ chối bảo lưu", resume: "Xếp lớp học lại", preferences: "Điều chỉnh nguyện vọng", close: "Kết thúc bảo lưu" };
const columns: DataTableColumn[] = [
  { key: "index", label: "STT", className: "w-14 text-center" }, { key: "student", label: "Học viên", className: "min-w-48" },
  { key: "course", label: "Khóa học / Lớp cũ", className: "min-w-48" },
  { key: "date", label: "Ngày yêu cầu", className: "whitespace-nowrap" }, { key: "reason", label: "Lý do", className: "min-w-40" },
  { key: "status", label: "Trạng thái", className: "whitespace-nowrap" }, { key: "actions", label: "Thao tác", className: "text-center" },
];

function ReservationDialog({ token, row, action, onClose, onSaved }: {
  token: string; row: CourseReservation; action: "detail" | "approve" | "reject" | "close"; onClose: () => void; onSaved: () => void;
}) {
  const [reason, setReason] = useState("");
  const [refund, setRefund] = useState(false);
  const [handled, setHandled] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const saving = useRef(false);
  const formId = useId();
  async function submit(event: FormEvent) {
    event.preventDefault();
    if (saving.current || action === "detail") return;
    if (action !== "approve" && !reason.trim()) { setError("Vui lòng nhập lý do."); return; }
    if (action === "close" && refund && !handled) { setError("Cần hoàn tất xử lý hoàn tiền bên ngoài hệ thống trước khi kết thúc."); return; }
    saving.current = true; setBusy(true); setError("");
    try {
      await apiRequest(token, `/staff/course-reservations/${row.id}/${action}`, { method: "POST",
        ...(action !== "approve" ? { body: JSON.stringify({ reason: reason.trim(), ...(action === "close" ? { refund_required: refund, refund_completed: handled } : {}) }) } : {}),
      });
      onSaved();
    } catch (cause) { setError(registrationError(cause)); }
    finally { saving.current = false; setBusy(false); }
  }
  return <Modal title={actionLabels[action]} busy={busy} onClose={onClose} footer={<>
    <Button variant="secondary" disabled={busy} onClick={onClose}>Đóng</Button>
    {action !== "detail" && <Button type="submit" form={formId} variant={action === "approve" ? "primary" : "danger"} disabled={busy}>{busy ? "Đang lưu…" : actionLabels[action]}</Button>}
  </>}>
    <form id={formId} noValidate onSubmit={submit} className="space-y-4 text-sm">
      <div><p className="wrap-anywhere text-lg font-bold">{row.student_name}</p><p className="wrap-anywhere">{row.student_email}{row.student_phone ? ` · ${row.student_phone}` : ""}</p></div>
      <ReservationBadge reservation={row} />
      <dl className="space-y-2">{[["Khóa học", row.course_name], ["Lớp ban đầu", row.original_class_name], ["Ngày yêu cầu", formatDateTime(row.created_at)], ["Số buổi hoàn thành khi gửi", row.completed_sessions_at_request]].map(([label, value]) =>
        <div key={label} className="grid grid-cols-2 gap-3"><dt className="text-pororo-ink/75">{label}</dt><dd className="wrap-anywhere font-semibold">{value}</dd></div>)}</dl>
      <p className="whitespace-pre-wrap wrap-anywhere">Lý do yêu cầu: {row.reason}</p>
      {row.reviewed_at && <p>Xét duyệt: {formatDateTime(row.reviewed_at)}</p>}
      {row.review_note && <p className="whitespace-pre-wrap wrap-anywhere">Lý do xét duyệt: {row.review_note}</p>}
      {row.resumed_at && <p>Học trở lại: {formatDateTime(row.resumed_at)}</p>}
      {row.closed_at && <div className="space-y-2"><p>Kết thúc: {formatDateTime(row.closed_at)}</p><p className="whitespace-pre-wrap wrap-anywhere">Lý do kết thúc: {row.closure_reason}</p><p>{row.refund_required ? "Đã hoàn tất xử lý hoàn tiền bên ngoài hệ thống." : "Không phát sinh hoàn tiền."}</p></div>}
      {action === "approve" && <p className="rounded-lg bg-pororo-content p-3">Phê duyệt sẽ kết thúc ghi danh ở lớp cũ và chuyển học viên sang Đang bảo lưu. Giữ lịch sử điểm danh, điểm và nhận xét. Không xét lại ngưỡng hai buổi tại thời điểm duyệt.</p>}
      {(action === "reject" || action === "close") && <FormField id="reservation-review-reason" label={action === "reject" ? "Lý do từ chối" : "Lý do kết thúc"} required>
        <Textarea id="reservation-review-reason" required maxLength={500} disabled={busy} value={reason} onChange={(event) => { setReason(event.target.value); setError(""); }} />
      </FormField>}
      {action === "close" && <fieldset disabled={busy} className="space-y-3"><legend className="mb-2 font-semibold">Xác nhận xử lý với học viên</legend>
        <p>Chỉ kết thúc sau khi trung tâm đã trao đổi trực tiếp và hoàn tất xử lý liên quan. Học viên sẽ được đăng ký khóa khác.</p>
        <label className="flex items-start gap-2"><input type="checkbox" checked={refund} className={`mt-1 accent-pororo-active ${focusRing}`} onChange={(event) => { setRefund(event.target.checked); setHandled(false); }} />Có phát sinh hoàn tiền</label>
        {refund && <label className="flex items-start gap-2"><input type="checkbox" checked={handled} className={`mt-1 accent-pororo-active ${focusRing}`} onChange={(event) => setHandled(event.target.checked)} />Đã hoàn tất xử lý hoàn tiền bên ngoài hệ thống</label>}
      </fieldset>}
      {error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-red-800">{error}</p>}
    </form>
  </Modal>;
}

export default function ReservationManager({ token, role }: { token: string; role: "admin" | "consultant" }) {
  const [query, setQuery] = useState({ q: "", status: "", page: 1, limit: 10 });
  const [search, setSearch] = useState("");
  const [revision, setRevision] = useState(0);
  const [data, setData] = useState<{ items: CourseReservation[]; total: number } | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [menu, setMenu] = useState<{ row: CourseReservation; anchor: HTMLButtonElement } | null>(null);
  const [dialog, setDialog] = useState<{ action: Action; row: CourseReservation; request?: RegistrationRequest } | null>(null);
  const [opening, setOpening] = useState(false);
  const [toast, setToast] = useState("");
  const opener = useRef<AbortController | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    const params = new URLSearchParams({ q: query.q, limit: String(query.limit), offset: String((query.page - 1) * query.limit) });
    if (query.status) params.set("status", query.status);
    apiRequest<{ items: CourseReservation[]; total: number }>(token, `/staff/course-reservations?${params}`, { signal: controller.signal })
      .then((value) => { if (!controller.signal.aborted) { setData(value); setError(""); } })
      .catch((cause) => { if (!controller.signal.aborted) setError(registrationError(cause)); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [token, query, revision]);
  useEffect(() => () => opener.current?.abort(), []);
  function refresh() { setLoading(true); setRevision((v) => v + 1); }
  function saved(message: string) { setDialog(null); setToast(message); refresh(); }
  async function openReservation(action: Action, id: string) {
    const row = data?.items.find((item) => item.id === id);
    if (!row) return;
    setMenu(null); setError(""); setOpening(true); opener.current?.abort();
    const controller = new AbortController(); opener.current = controller;
    try {
      const [fresh, request] = await Promise.all([
        apiRequest<CourseReservation>(token, `/staff/course-reservations/${row.id}`, { signal: controller.signal }),
        action === "resume" || action === "preferences" ? apiRequest<RegistrationRequest>(token, `/staff/registration-requests/${row.request_id}`, { signal: controller.signal }) : Promise.resolve(undefined),
      ]);
      if (!controller.signal.aborted) setDialog({ action, row: fresh, request });
    } catch (cause) { if (!controller.signal.aborted) setError(registrationError(cause)); }
    finally { if (!controller.signal.aborted) setOpening(false); }
  }
  const menuItems = menu ? [
    { id: "detail", label: actionLabels.detail, onSelect: () => void openReservation("detail", menu.row.id) },
    ...(menu.row.status === "pending" ? [
      { id: "approve", label: actionLabels.approve, onSelect: () => void openReservation("approve", menu.row.id) },
      { id: "reject", label: actionLabels.reject, danger: true, onSelect: () => void openReservation("reject", menu.row.id) },
    ] : []),
    ...(menu.row.status === "active" ? [
      { id: "preferences", label: actionLabels.preferences, onSelect: () => void openReservation("preferences", menu.row.id) },
      { id: "resume", label: actionLabels.resume, onSelect: () => void openReservation("resume", menu.row.id) },
      ...(role === "admin" ? [{ id: "close", label: actionLabels.close, danger: true, onSelect: () => void openReservation("close", menu.row.id) }] : []),
    ] : []),
  ] : [];
  const cell = `${tableStyles.cell} align-middle`;
  return <section className="min-w-0 space-y-4" aria-busy={loading || opening}>
    <form className="grid items-end gap-3 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto_auto]" onSubmit={(event) => { event.preventDefault(); setLoading(true); setQuery({ ...query, q: search.trim(), page: 1 }); }}>
      <label className="min-w-0 space-y-1 text-sm font-semibold">Tìm học viên, khóa hoặc lớp<Input type="search" maxLength={150} value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Tên, email, điện thoại, khóa, lớp…" /></label>
      <label className="min-w-0 space-y-1 text-sm font-semibold">Trạng thái bảo lưu<Select value={query.status} onChange={(event) => { setLoading(true); setQuery({ ...query, status: event.target.value, page: 1 }); }}>
        <option value="">Tất cả</option>{Object.entries(reservationLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
      </Select></label><Button type="submit" disabled={loading}>Tìm</Button><Button variant="secondary" disabled={loading} onClick={refresh}>Tải lại</Button>
    </form>
    {toast && <p role="status" className="rounded-lg bg-green-50 p-3 text-sm text-green-800">{toast}</p>}
    {error && <div role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-800"><p>{error}</p><Button variant="secondary" disabled={loading} onClick={refresh}>Thử tải lại</Button></div>}
    {opening && <p role="status" className="text-sm">Đang tải hồ sơ bảo lưu…</p>}
    <div className="overflow-hidden rounded-xl border border-pororo-border">
    <DataTable columns={columns} caption="Danh sách bảo lưu" scrollLabel="Bảng bảo lưu có thể cuộn ngang">
      {!loading && (data?.items ?? []).map((row, index) => <tr key={row.id} className={tableStyles.row}>
        <td className={`${cell} text-center`}>{(query.page - 1) * query.limit + index + 1}</td>
        <td className={cell}><div className="flex items-center gap-2"><AccountAvatar name={row.student_name} /><div className="min-w-0"><p className="max-w-56 wrap-anywhere font-semibold">{row.student_name}</p><p className="max-w-56 truncate text-xs text-pororo-ink/75" title={row.student_email}>{row.student_email}</p></div></div></td>
        <td className={cell}><p className="max-w-64 wrap-anywhere font-semibold">{row.course_name}</p><p className="mt-0.5 text-xs text-pororo-ink/75">{row.original_class_name}</p></td><td className={`${cell} whitespace-nowrap tabular-nums`}>{formatDateTime(row.created_at)}</td>
        <td className={`${cell} max-w-60`}><p className="line-clamp-2 whitespace-pre-wrap wrap-anywhere" title={row.reason}>{row.reason}</p></td><td className={`${cell} whitespace-nowrap`}><ReservationBadge reservation={row} /></td>
        <td className={tableStyles.actionCell}><div className="flex items-center justify-center gap-2 whitespace-nowrap"><Button variant="secondary" disabled={opening} onClick={() => void openReservation("detail", row.id)}>Chi tiết</Button><ActionMenuTrigger aria-label={`Thao tác bảo lưu của ${row.student_name}`} aria-expanded={menu?.row.id === row.id} aria-controls={menu?.row.id === row.id ? "reservation-actions" : undefined} disabled={opening} onClick={(event) => setMenu({ row, anchor: event.currentTarget })} /></div></td>
      </tr>)}
      {(loading || !data?.items.length) && <tr><td colSpan={columns.length} role={loading ? "status" : undefined} className="p-6 text-center text-sm">{loading ? "Đang tải hồ sơ bảo lưu…" : error ? "Không thể tải danh sách. Vui lòng thử lại." : "Không có hồ sơ bảo lưu phù hợp."}</td></tr>}
    </DataTable>
    <Pagination page={query.page} pageSize={query.limit} total={data?.total ?? 0} itemCount={data?.items.length ?? 0} loading={loading} disabled={loading || !!error} ariaLabel="Phân trang bảo lưu" onPageChange={(page) => { setLoading(true); setQuery({ ...query, page }); }} onPageSizeChange={(limit) => { setLoading(true); setQuery({ ...query, page: 1, limit }); }} />
    </div>
    {menu && <ActionMenu id="reservation-actions" ariaLabel="Thao tác hồ sơ bảo lưu" anchor={menu.anchor} onClose={() => setMenu(null)} items={menuItems} />}
    {dialog && (dialog.action === "resume" && dialog.request ? <DemandAssignmentDialog token={token} requests={[dialog.request]} reservationId={dialog.row.id} onClose={() => setDialog(null)} onAssigned={() => saved("Đã ghi danh học lại, hồ sơ bảo lưu kết thúc.")} onReload={refresh} onClassCreated={refresh} />
      : dialog.action === "preferences" && dialog.request ? <DemandActionDialog token={token} request={dialog.request} reservationId={dialog.row.id} action="preferences" onClose={() => setDialog(null)} onSuccess={() => saved("Đã cập nhật nguyện vọng với sự đồng ý của học viên.")} />
        : ["detail", "approve", "reject", "close"].includes(dialog.action) && <ReservationDialog token={token} row={dialog.row} action={dialog.action as "detail" | "approve" | "reject" | "close"} onClose={() => setDialog(null)} onSaved={() => saved("Đã cập nhật hồ sơ bảo lưu.")} />)}
  </section>;
}
