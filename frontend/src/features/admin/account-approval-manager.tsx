"use client";

import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { DataTable, type DataTableColumn } from "@/components/ui/data-table";
import { Input, Select } from "@/components/ui/form-controls";
import { ConfirmDialog } from "@/components/ui/modal";
import { Pagination } from "@/components/ui/pagination";
import { tableStyles } from "@/components/ui/styles";
import { adminRequest, ApiError } from "@/lib/api/admin-api";
import { AccountAvatar, accountError, accountLabels, dateLabel } from "./account-ui";

type PendingStaff = {
  id: string; full_name: string; email: string; phone: string | null;
  role: "teacher" | "consultant"; status: "pending"; created_at: string;
};
type View = { q: string; role: PendingStaff["role"] | ""; page: number; limit: number };
const columns: DataTableColumn[] = [
  { key: "index", label: "STT", className: "w-[5%] text-center whitespace-nowrap" },
  { key: "name", label: "Họ tên", className: "w-[32%] whitespace-nowrap" },
  { key: "contact", label: "Liên hệ", className: "w-[33%] whitespace-nowrap" },
  { key: "role", label: "Vai trò", className: "w-[15%] whitespace-nowrap" },
  { key: "actions", label: "Thao tác", className: "w-[15%] text-center whitespace-nowrap" },
];
const cell = `${tableStyles.cell} align-middle lg:py-2.5`;

function filterStaff(items: PendingStaff[], q: string, role: View["role"]): PendingStaff[] {
  const term = q.trim().toLocaleLowerCase("vi-VN");
  return items.filter((item) => (!role || item.role === role) && (!term ||
    item.full_name.toLocaleLowerCase("vi-VN").includes(term) || item.email.toLocaleLowerCase("vi-VN").includes(term)));
}
function RoleBadge({ role }: { role: PendingStaff["role"] }) {
  return <span className={`inline-flex whitespace-nowrap rounded-full px-3 py-1 text-xs font-semibold ${role === "teacher" ? "bg-purple-100 text-purple-800" : "bg-pororo-hover text-pororo-ink"}`}>{accountLabels[role]}</span>;
}
function UserCheckIcon() {
  return <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" className="h-5 w-5 shrink-0"><circle cx="8" cy="7" r="4" /><path d="M2 21v-2a6 6 0 0 1 12 0v2m2-10 2 2 4-4" /></svg>;
}

export default function AccountApprovalManager({ token }: { token: string }) {
  const [staff, setStaff] = useState<PendingStaff[]>([]);
  const [search, setSearch] = useState("");
  const [view, setView] = useState<View>({ q: "", role: "", page: 1, limit: 10 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);
  const [selected, setSelected] = useState<PendingStaff | null>(null);
  const [saving, setSaving] = useState(false);
  const [approvalError, setApprovalError] = useState("");
  const [unavailable, setUnavailable] = useState(false);
  const [toast, setToast] = useState("");
  const refreshing = useRef(true);
  const submitting = useRef(false);

  useEffect(() => {
    const controller = new AbortController();
    adminRequest<PendingStaff[]>(token, "/staff/pending", { signal: controller.signal }).then((items) => {
      if (controller.signal.aborted) return;
      const sorted = [...items].sort((a, b) => Date.parse(a.created_at) - Date.parse(b.created_at) || a.id.localeCompare(b.id));
      setStaff(sorted); setError("");
      setView((current) => {
        const page = Math.min(current.page, Math.max(1, Math.ceil(filterStaff(sorted, current.q, current.role).length / current.limit)));
        return page === current.page ? current : { ...current, page };
      });
    }).catch((failure) => { if (!controller.signal.aborted) { setStaff([]); setError(accountError(failure)); } })
      .finally(() => { if (!controller.signal.aborted) { refreshing.current = false; setLoading(false); } });
    return () => controller.abort();
  }, [token, revision]);
  useEffect(() => {
    const term = search.trim();
    if (term === view.q) return;
    const timer = window.setTimeout(() => setView((current) => ({ ...current, q: term, page: 1 })), 350);
    return () => window.clearTimeout(timer);
  }, [search, view.q]);
  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(""), 5000);
    return () => window.clearTimeout(timer);
  }, [toast]);

  function reload() {
    refreshing.current = true; setLoading(true); setError(""); setRevision((value) => value + 1);
  }
  function manualReload() { if (!refreshing.current && !submitting.current) reload(); }
  function changeView(change: Partial<View>) {
    setView((current) => ({ ...current, ...change, q: search.trim(), ...(search.trim() !== current.q ? { page: 1 } : {}) }));
  }
  function selectAccount(item: PendingStaff) { setSelected(item); setApprovalError(""); setUnavailable(false); }
  async function approve() {
    if (!selected || submitting.current || unavailable) return;
    const account = selected;
    submitting.current = true; setSaving(true); setApprovalError("");
    try {
      await adminRequest(token, `/staff/${account.id}/approve`, { method: "POST" });
      setStaff((items) => items.filter((item) => item.id !== account.id));
      setSelected(null); setToast("Đã phê duyệt tài khoản thành công."); reload();
    } catch (failure) {
      if (failure instanceof ApiError && (failure.status === 409 || failure.status === 404)) {
        setApprovalError(failure.status === 409
          ? "Tài khoản không còn đủ điều kiện phê duyệt hoặc đã được Admin khác xử lý. Hãy đóng modal và kiểm tra danh sách đang được tải lại."
          : "Không tìm thấy tài khoản. Hãy đóng modal và kiểm tra danh sách đang được tải lại.");
        setUnavailable(true); reload();
      } else setApprovalError(accountError(failure));
    } finally { submitting.current = false; setSaving(false); }
  }

  const filtered = filterStaff(staff, view.q, view.role);
  const page = Math.min(view.page, Math.max(1, Math.ceil(filtered.length / view.limit)));
  const offset = (page - 1) * view.limit;
  const rows = filtered.slice(offset, offset + view.limit);
  const hasFilters = Boolean(view.q || view.role);

  return <section className="space-y-5 text-pororo-ink" aria-busy={loading}>
    <div><h2 className="text-2xl font-extrabold sm:text-[28px]">Phê duyệt tài khoản</h2><p className="mt-2 text-sm text-pororo-ink/75">Xét duyệt tài khoản giáo viên và tư vấn viên đăng ký tại trung tâm.</p></div>
    <div className="grid items-end gap-3 sm:grid-cols-[minmax(0,1fr)_auto] xl:grid-cols-[minmax(0,1fr)_minmax(12rem,15rem)_auto]">
      <div className="relative min-w-0 sm:col-span-2 xl:col-span-1">
        <label htmlFor="approval-search" className="sr-only">Tìm họ tên, email</label>
        <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" className="pointer-events-none absolute left-3.5 top-3 h-5 w-5 text-pororo-ink/65"><circle cx="10.5" cy="10.5" r="6.5" /><path d="m16 16 4 4" /></svg>
        <Input id="approval-search" name="approval-search" value={search} autoComplete="off" maxLength={255} className="pl-11" placeholder="Tìm họ tên, email…" onChange={(event) => setSearch(event.target.value)} />
      </div>
      <Select name="approval-role" aria-label="Lọc vai trò" value={view.role} onChange={(event) => changeView({ role: event.target.value as View["role"], page: 1 })}>
        <option value="">Tất cả vai trò</option><option value="teacher">Giáo viên</option><option value="consultant">Tư vấn viên</option>
      </Select>
      <Button variant="secondary" disabled={loading || saving} onClick={manualReload} className="inline-flex items-center justify-center gap-2">
        <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" className="h-4 w-4"><path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8M21 3v5h-5M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16M8 16H3v5" /></svg>
        {loading ? "Đang tải…" : "Tải lại"}
      </Button>
    </div>
    {toast && <p role="status" className="rounded-lg bg-green-50 p-3 text-sm text-green-800">{toast}</p>}
    <div className="overflow-hidden rounded-xl border border-pororo-border">
      <p className="px-4 py-2 text-xs text-pororo-ink/75 sm:hidden">Vuốt ngang để xem đầy đủ thông tin và thao tác.</p>
      <DataTable caption="Danh sách tài khoản đang chờ phê duyệt" columns={columns}>
        {loading ? <tr><td colSpan={5} role="status" className="p-6 text-center">Đang tải tài khoản chờ duyệt…</td></tr> : error ? <tr><td colSpan={5} className="p-6 text-center"><p role="alert" className="mb-3 text-red-800">{error}</p><Button variant="secondary" onClick={manualReload}>Thử tải lại</Button></td></tr> : !rows.length ? <tr><td colSpan={5} className="p-6 text-center">
          {hasFilters && staff.length > 0 ? <><p className="font-semibold">Không tìm thấy tài khoản phù hợp.</p><Button variant="secondary" className="mt-3" onClick={() => { setSearch(""); setView((current) => ({ ...current, q: "", role: "", page: 1 })); }}>Xóa tìm kiếm và bộ lọc</Button></>
            : <><span className="mb-2 inline-flex text-pororo-active"><UserCheckIcon /></span><p className="font-semibold">Không có tài khoản chờ phê duyệt.</p><p className="mt-1 text-sm text-pororo-ink/75">Tất cả tài khoản đăng ký hiện tại đã được xử lý.</p></>}
        </td></tr> : rows.map((item, index) => <tr key={item.id} className={tableStyles.row}>
          <td className={`${tableStyles.indexCell} align-middle tabular-nums lg:py-2.5`}>{offset + index + 1}</td>
          <td className={cell}><div className="flex min-w-44 items-center gap-3"><AccountAvatar name={item.full_name} /><div className="min-w-0"><p className="break-words font-semibold">{item.full_name}</p><p className="mt-1 text-xs text-pororo-ink/75">Đăng ký: {dateLabel(item.created_at)}</p></div></div></td>
          <td className={cell}><p className="min-w-44 max-w-72 break-all">{item.email}</p><p className="mt-1 text-xs text-pororo-ink/75">{item.phone?.trim() || "Chưa cập nhật"}</p></td>
          <td className={cell}><RoleBadge role={item.role} /></td>
          <td className={`${tableStyles.actionCell} align-middle lg:py-2.5`}><Button disabled={saving || Boolean(selected)} aria-label={`Phê duyệt tài khoản ${item.full_name}`} onClick={() => selectAccount(item)}>Phê duyệt</Button></td>
        </tr>)}
      </DataTable>
      <Pagination page={page} pageSize={view.limit} total={filtered.length} itemCount={rows.length} loading={loading} disabled={loading || Boolean(error) || Boolean(selected)} ariaLabel="Phân trang tài khoản chờ duyệt"
        onPageChange={(page) => changeView({ page })} onPageSizeChange={(limit) => changeView({ limit, page: 1 })} />
    </div>
    {selected && <ConfirmDialog title="Phê duyệt tài khoản" size="compact" busy={saving} cancelLabel="Quay lại" confirmLabel={saving ? "Đang phê duyệt…" : "Xác nhận phê duyệt"} confirmVariant="primary" confirmDisabled={unavailable} onClose={() => { if (!submitting.current) setSelected(null); }} onConfirm={approve}>
      <div className="space-y-4 text-sm">
        <p>Bạn có chắc chắn muốn phê duyệt tài khoản sau đây?</p>
        <div className="flex items-center gap-3 rounded-lg bg-pororo-content p-3"><AccountAvatar name={selected.full_name} /><div className="min-w-0"><p className="break-words font-semibold">{selected.full_name}</p><p className="my-1 break-all text-xs text-pororo-ink/75">{selected.email}</p><RoleBadge role={selected.role} /></div></div>
        <p className="text-pororo-ink/75">Sau khi được phê duyệt, người dùng có thể đăng nhập và sử dụng các chức năng tương ứng với vai trò của mình, nếu đáp ứng các điều kiện đăng nhập hiện tại.</p>
        {approvalError && <p role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-red-800">{approvalError}</p>}
      </div>
    </ConfirmDialog>}
  </section>;
}
