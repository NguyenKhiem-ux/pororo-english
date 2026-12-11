"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ActionMenu, ActionMenuTrigger } from "@/components/ui/action-menu";
import { Button } from "@/components/ui/button";
import { DataTable, type DataTableColumn } from "@/components/ui/data-table";
import { Input, Select } from "@/components/ui/form-controls";
import { Modal } from "@/components/ui/modal";
import { Pagination } from "@/components/ui/pagination";
import { tableStyles } from "@/components/ui/styles";
import { adminRequest, ApiError } from "@/lib/api/admin-api";
import {
  CurrentClasses, AccountAvatar, AccountDetails, AccountForm, AccountStatus, AccountStatusDialog, dateLabel, accountError, accountLabels,
  type Account, type AccountInput, type AccountProfile,
} from "./account-ui";

type Query = { q: string; status: AccountProfile["status"] | ""; sort: "created_at" | "full_name"; limit: number; offset: number };
type DialogKind = "details" | "edit" | "lock" | "unlock";
type Dialog = { kind: DialogKind; id: string; item?: Account; loading?: boolean; error?: string };
const baseColumns: DataTableColumn[] = [
  { key: "index", label: "STT", className: "w-[5%] whitespace-nowrap text-center" },
  { key: "student", label: "Học viên", className: "w-[25%] whitespace-nowrap" },
  { key: "contact", label: "Liên hệ", className: "w-[28%] whitespace-nowrap" },
  { key: "classes", label: "Lớp hiện tại", className: "w-[20%] whitespace-nowrap" },
  { key: "status", label: "Trạng thái", className: "w-[14%] whitespace-nowrap" },
  { key: "actions", label: "Thao tác", className: "w-[8%] whitespace-nowrap text-center" },
];
const cell = `${tableStyles.cell} align-middle lg:py-2.5`;

export default function AccountManager({ token, role }: { token: string; role: AccountProfile["role"] }) {
  const teacher = role === "teacher";
  const consultant = role === "consultant";
  const title = accountLabels[role];
  const label = title.toLocaleLowerCase("vi-VN");
  const endpoint = `${role}s`;
  const titles = { details: `Chi tiết ${label}`, edit: `Chỉnh sửa thông tin ${label}`, lock: `Khóa tài khoản ${label}`, unlock: `Mở khóa tài khoản ${label}` };
  const columns = baseColumns.filter((column) => !consultant || column.key !== "classes").map((column) => {
    if (column.key === "student") return { ...column, label: title, className: consultant ? "w-[35%] whitespace-nowrap" : column.className };
    if (column.key === "classes") return { ...column, label: teacher ? "Lớp phụ trách" : "Lớp hiện tại" };
    if (column.key === "contact" && consultant) return { ...column, className: "w-[38%] whitespace-nowrap" };
    return column;
  });
  const [items, setItems] = useState<Account[]>([]);
  const [total, setTotal] = useState(0);
  const [search, setSearch] = useState("");
  const [toolbarChosen, setToolbarChosen] = useState({ status: false, sort: false });
  const [query, setQuery] = useState<Query>({ q: "", status: "", sort: "created_at", limit: 10, offset: 0 });
  const [revision, setRevision] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [toast, setToast] = useState("");
  const [menu, setMenu] = useState<{ item: Account; anchor: HTMLButtonElement } | null>(null);
  const [dialog, setDialog] = useState<Dialog | null>(null);
  const detailController = useRef<AbortController | null>(null);
  const closeMenu = useCallback(() => setMenu(null), []);

  useEffect(() => {
    const controller = new AbortController();
    let redirected = false;
    const params = new URLSearchParams({ q: query.q, sort_by: query.sort, sort_order: query.sort === "created_at" ? "desc" : "asc", limit: String(query.limit), offset: String(query.offset) });
    if (query.status) params.set("status", query.status);
    adminRequest<{ items: Account[]; total: number }>(token, `/${endpoint}?${params}`, { signal: controller.signal }).then((data) => {
      if (controller.signal.aborted) return;
      if (query.offset > 0 && query.offset >= data.total) {
        redirected = true;
        setQuery((current) => ({ ...current, offset: Math.max(0, Math.ceil(data.total / current.limit) - 1) * current.limit }));
        return;
      }
      setItems(data.items); setTotal(data.total); setError("");
    }).catch((failure) => { if (!controller.signal.aborted) { setItems([]); setTotal(0); setError(accountError(failure)); } })
      .finally(() => { if (!controller.signal.aborted && !redirected) setLoading(false); });
    return () => controller.abort();
  }, [token, endpoint, query, revision]);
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
    setMenu(null); setLoading(true); setError("");
    setQuery((current) => ({ ...current, ...change, q: search.trim(), ...(search.trim() !== current.q ? { offset: 0 } : {}) }));
  }
  function refresh() { setMenu(null); setLoading(true); setError(""); setRevision((value) => value + 1); }
  function closeDialog() { detailController.current?.abort(); setDialog(null); }
  async function open(kind: DialogKind, id: string) {
    setMenu(null); detailController.current?.abort();
    const controller = new AbortController(); detailController.current = controller;
    setDialog({ kind, id, loading: true });
    try {
      const item = await adminRequest<Account>(token, `/${endpoint}/${id}`, { signal: controller.signal });
      if (!controller.signal.aborted) setDialog({ kind, id, item });
    } catch (failure) { if (!controller.signal.aborted) setDialog({ kind, id, error: accountError(failure) }); }
  }
  async function update(account: Account, data: AccountInput) {
    const updated = await adminRequest<AccountProfile>(token, `/${endpoint}/${account.id}`, { method: "PUT", body: JSON.stringify({ full_name: data.full_name, phone: data.phone }) });
    setItems((items) => items.map((item) => item.id === updated.id ? { ...item, full_name: updated.full_name, phone: updated.phone, status: updated.status } : item));
    closeDialog(); setToast(`Cập nhật thông tin ${label} thành công.`); refresh();
  }
  async function changeStatus(account: Account, action: "lock" | "unlock") {
    try {
      const updated = await adminRequest<AccountProfile>(token, `/${endpoint}/${account.id}/${action}`, { method: "POST" });
      setItems((items) => items.map((item) => item.id === updated.id ? { ...item, full_name: updated.full_name, phone: updated.phone, status: updated.status } : item));
      closeDialog(); setToast(action === "lock" ? consultant ? "Đã khóa tài khoản và thu hồi các phiên đăng nhập. Toàn bộ dữ liệu nghiệp vụ được giữ nguyên." : teacher ? "Đã khóa tài khoản và thu hồi các phiên đăng nhập. Lịch sử phân công và dữ liệu giảng dạy được giữ nguyên." : "Đã khóa tài khoản và thu hồi các phiên đăng nhập. Ghi danh và dữ liệu học tập được giữ nguyên." : `Mở khóa tài khoản thành công. ${title} có thể đăng nhập lại bằng mật khẩu hiện tại.`); refresh();
    } catch (failure) {
      if (failure instanceof ApiError && failure.status === 409) refresh();
      throw failure;
    }
  }

  return <section className="mx-auto max-w-[1380px] space-y-6 text-pororo-ink">
    <div className="flex items-center gap-4">
      <span aria-hidden="true" className="grid h-14 w-14 shrink-0 place-items-center rounded-2xl bg-pororo-hover text-pororo-active"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" className="h-7 w-7"><circle cx="9" cy="7" r="3" /><path d="M3 21v-3a6 6 0 0 1 12 0v3M16 4a3 3 0 0 1 0 6m2 4a5 5 0 0 1 3 5v2" /></svg></span>
      <div><h2 className="text-2xl font-extrabold sm:text-[28px]">Quản lý {label}</h2><p className="mt-2 text-sm text-pororo-ink/75">{teacher ? "Quản lý hồ sơ, tài khoản và các lớp phụ trách của giáo viên tại trung tâm." : `Quản lý hồ sơ và tài khoản ${label} tại trung tâm.`}</p></div>
    </div>
    <section className="rounded-2xl border border-pororo-border bg-white" aria-label={`Danh sách ${label}`} aria-busy={loading}>
      <div className="grid items-end gap-4 border-b border-pororo-border p-4 sm:grid-cols-2 sm:p-5 xl:grid-cols-[minmax(0,1.6fr)_minmax(0,0.8fr)_minmax(0,1fr)]">
        <div className="relative min-w-0 sm:col-span-2 xl:col-span-1">
          <label htmlFor="student-search" className="sr-only">Tìm tên, email, số điện thoại</label>
          <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" className="pointer-events-none absolute left-3.5 top-3 h-5 w-5 stroke-current text-pororo-ink/65" strokeWidth="1.8" strokeLinecap="round"><circle cx="10.5" cy="10.5" r="6.5" /><path d="m16 16 4 4" /></svg>
          <Input id="student-search" name="student-search" autoComplete="off" maxLength={150} value={search} placeholder="Tìm tên, email, số điện thoại…" className="pl-11" onChange={(event) => { setSearch(event.target.value); setMenu(null); }} />
        </div>
        <label className={`min-w-0 text-sm font-semibold ${consultant ? "" : "space-y-2"}`}><span className={consultant ? "sr-only" : "block"}>Trạng thái</span><Select name="student-status" value={consultant ? toolbarChosen.status ? query.status || "all" : "" : query.status} onChange={(event) => {
          if (consultant) setToolbarChosen((current) => ({ ...current, status: true }));
          changeQuery({ status: (event.target.value === "all" ? "" : event.target.value) as Query["status"], offset: 0 });
        }}>
          {consultant && <option value="" hidden disabled>Trạng thái</option>}
          <option value={consultant ? "all" : ""}>Tất cả trạng thái</option><option value="active">Hoạt động</option><option value="inactive">Đã khóa</option>
        </Select></label>
        <label className={`min-w-0 text-sm font-semibold ${consultant ? "" : "space-y-2"}`}><span className={consultant ? "sr-only" : "block"}>Sắp xếp theo</span><Select name="student-sort" value={consultant && !toolbarChosen.sort ? "" : query.sort} onChange={(event) => {
          if (consultant) setToolbarChosen((current) => ({ ...current, sort: true }));
          changeQuery({ sort: event.target.value as Query["sort"], offset: 0 });
        }}>
          {consultant && <option value="" hidden disabled>Sắp xếp theo</option>}
          <option value="created_at">Ngày đăng ký</option><option value="full_name">Họ tên A–Z</option>
        </Select></label>
      </div>
      {toast && <p role="status" className="mx-5 mt-4 rounded-lg bg-green-50 p-3 text-sm text-green-800">{toast}</p>}
      <p className="px-4 py-2 text-xs text-pororo-ink/75 sm:hidden">Vuốt ngang để xem đầy đủ thông tin và thao tác.</p>
      <DataTable caption={`Danh sách hồ sơ và tài khoản ${label}`} columns={columns}>
        {loading ? <tr><td colSpan={columns.length} role="status" className="p-6 text-center">Đang tải danh sách {label}…</td></tr> : error ? <tr><td colSpan={columns.length} className="p-6 text-center"><p role="alert" className="mb-3 text-red-800">{error}</p><Button variant="secondary" onClick={refresh}>Thử tải lại</Button></td></tr> : !items.length ? <tr><td colSpan={columns.length} className="p-6 text-center text-pororo-ink/75">{query.q || query.status ? `Không có ${label} phù hợp với tìm kiếm và bộ lọc.` : `Chưa có ${label} thuộc phạm vi quản lý.`}</td></tr> : items.map((item, index) => <tr key={item.id} className={tableStyles.row}>
          <td className={`${tableStyles.indexCell} align-middle tabular-nums lg:py-2.5`}>{query.offset + index + 1}</td>
          <td className={cell}><div className="flex min-w-44 items-center gap-3"><AccountAvatar name={item.full_name} /><div className="min-w-0"><p className="break-words font-semibold">{item.full_name}</p><p className="mt-1 text-xs text-pororo-ink/75">Đăng ký: {dateLabel(item.created_at)}</p></div></div></td>
          <td className={cell}><p className="min-w-44 max-w-72 break-all">{item.email}</p><p className="mt-1 text-xs text-pororo-ink/75">{item.phone?.trim() || "Chưa cập nhật"}</p></td>
          {!consultant && <td className={cell}><CurrentClasses account={item} /></td>}
          <td className={cell}><AccountStatus status={item.status} /></td>
          <td className={`${tableStyles.actionCell} align-middle lg:py-2.5`}><ActionMenuTrigger aria-label={`Thao tác ${label} ${item.full_name}`} aria-expanded={menu?.item.id === item.id} aria-controls={menu?.item.id === item.id ? "student-actions" : undefined} onClick={(event) => setMenu({ item, anchor: event.currentTarget })} /></td>
        </tr>)}
      </DataTable>
      <Pagination page={Math.floor(query.offset / query.limit) + 1} pageSize={query.limit} total={total} itemCount={items.length} loading={loading} disabled={loading || Boolean(error)} ariaLabel={`Phân trang ${label}`}
        onPageChange={(page) => changeQuery({ offset: (page - 1) * query.limit })} onPageSizeChange={(limit) => changeQuery({ limit, offset: 0 })} />
    </section>
    {menu && <ActionMenu id="student-actions" ariaLabel={`Thao tác ${label} ${menu.item.full_name}`} anchor={menu.anchor} onClose={closeMenu} items={[
      { id: "details", label: "Xem chi tiết", onSelect: () => open("details", menu.item.id) },
      { id: "edit", label: "Chỉnh sửa thông tin", onSelect: () => open("edit", menu.item.id) },
      { id: "status", label: menu.item.status === "active" ? "Khóa tài khoản" : "Mở khóa tài khoản", separator: true, danger: menu.item.status === "active", onSelect: () => open(menu.item.status === "active" ? "lock" : "unlock", menu.item.id) },
    ]} />}
    {dialog && (dialog.loading || dialog.error) ? <Modal title={titles[dialog.kind]} onClose={closeDialog} footer={<Button variant="secondary" onClick={closeDialog}>Đóng</Button>}>
      {dialog.loading ? <p role="status">Đang tải hồ sơ {label}…</p> : <div role="alert" className="space-y-3 text-sm text-red-800"><p>{dialog.error}</p><Button variant="secondary" onClick={() => open(dialog.kind, dialog.id)}>Thử tải lại</Button></div>}
    </Modal> : dialog?.item && (dialog.kind === "details" ? <AccountDetails key={dialog.id} token={token} account={dialog.item} onClose={closeDialog} onEdit={() => open("edit", dialog.id)} />
      : dialog.kind === "edit" ? <AccountForm key={dialog.id} account={dialog.item} onClose={closeDialog} onSave={(data) => update(dialog.item!, data)} />
      : <AccountStatusDialog key={`${dialog.id}-${dialog.kind}`} account={dialog.item} action={dialog.kind} onClose={closeDialog} onConfirm={() => changeStatus(dialog.item!, dialog.kind as "lock" | "unlock")} />)}
  </section>;
}
