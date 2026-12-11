"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { adminRequest } from "@/lib/api/admin-api";
import { ActionMenu, ActionMenuTrigger } from "@/components/ui/action-menu";
import { Button } from "@/components/ui/button";
import { DataTable } from "@/components/ui/data-table";
import { Input, Select } from "@/components/ui/form-controls";
import { Modal } from "@/components/ui/modal";
import { Pagination } from "@/components/ui/pagination";
import { tableStyles } from "@/components/ui/styles";
import { RoomFormModal, RoomDetailModal, RoomDeleteModal, roomColumns, roomError, statusLabels, type Room, type RoomInput, type RoomStatus } from "./room-ui";

const sortOptions = {
  name: { label: "Tên phòng", sort_by: "name", sort_order: "asc" },
  capacity_asc: { label: "Sức chứa tăng dần", sort_by: "capacity", sort_order: "asc" },
  capacity_desc: { label: "Sức chứa giảm dần", sort_by: "capacity", sort_order: "desc" },
} as const;

type Query = { q: string; status: RoomStatus | ""; sort: keyof typeof sortOptions; limit: number; offset: number };
type DialogState = { kind: "form" | "details" | "delete"; id?: string; item?: Room; loading?: boolean; error?: string };

export default function RoomManager({ token }: { token: string }) {
  const [rooms, setRooms] = useState<Room[]>([]);
  const [total, setTotal] = useState(0);
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState<Query>({ q: "", status: "", sort: "name", limit: 20, offset: 0 });
  const [revision, setRevision] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [menu, setMenu] = useState<{ item: Room; anchor: HTMLButtonElement } | null>(null);
  const [modal, setModal] = useState<DialogState | null>(null);
  const [toast, setToast] = useState("");
  const detailController = useRef<AbortController | null>(null);
  const closeMenu = useCallback(() => setMenu(null), []);

  useEffect(() => {
    const controller = new AbortController();
    let redirected = false;
    const sort = sortOptions[query.sort];
    const params = new URLSearchParams({ q: query.q, sort_by: sort.sort_by, sort_order: sort.sort_order, limit: String(query.limit), offset: String(query.offset) });
    if (query.status) params.set("status", query.status);
    adminRequest<{ items: Room[]; total: number }>(token, `/rooms?${params}`, { signal: controller.signal })
      .then((data) => {
        if (controller.signal.aborted) return;
        if (query.offset > 0 && query.offset >= data.total) {
          redirected = true;
          setQuery((current) => ({ ...current, offset: Math.max(0, Math.ceil(data.total / current.limit) - 1) * current.limit }));
          return;
        }
        setRooms(data.items); setTotal(data.total); setError("");
      })
      .catch((failure) => { if (!controller.signal.aborted) { setRooms([]); setTotal(0); setError(roomError(failure)); } })
      .finally(() => { if (!controller.signal.aborted && !redirected) setLoading(false); });
    return () => controller.abort();
  }, [token, query, revision]);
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
  async function open(kind: "form" | "details" | "delete", row: Room) {
    setMenu(null); detailController.current?.abort();
    const controller = new AbortController(); detailController.current = controller;
    setModal({ kind, id: row.id, loading: true });
    try {
      const item = await adminRequest<Room>(token, `/rooms/${row.id}`, { signal: controller.signal });
      if (!controller.signal.aborted) setModal({ kind, id: row.id, item });
    } catch (failure) {
      if (!controller.signal.aborted) setModal({ kind, id: row.id, error: roomError(failure) });
    }
  }
  async function saveRoom(item: Room | undefined, data: RoomInput) {
    await adminRequest<Room>(token, item ? `/rooms/${item.id}` : "/rooms", { method: item ? "PUT" : "POST", body: JSON.stringify(data) });
    setModal(null);
    setToast(item ? "Cập nhật phòng học thành công." : "Thêm phòng học thành công.");
    refresh(!item);
  }
  async function deleteRoom(item: Room) {
    await adminRequest<void>(token, `/rooms/${item.id}`, { method: "DELETE" });
    setModal(null); setToast("Xóa phòng học thành công."); refresh();
  }

  return <section className="mx-auto max-w-[1380px] space-y-6 text-pororo-ink">
    <div className="flex flex-wrap items-center justify-between gap-4">
      <div><h2 className="text-2xl font-extrabold sm:text-[28px]">Quản lý phòng học</h2><p className="mt-2 text-sm text-pororo-ink/75">Quản lý danh sách, sức chứa và trạng thái phòng học</p></div>
      <Button onClick={() => setModal({ kind: "form" })}><span aria-hidden="true" className="mr-2 text-lg leading-none">+</span>Thêm phòng học</Button>
    </div>
    <section aria-label="Danh sách phòng học" aria-busy={loading} className="rounded-2xl border border-pororo-border bg-white">
      <div className="grid grid-cols-1 items-end gap-4 border-b border-pororo-border p-4 sm:grid-cols-2 sm:p-5 xl:grid-cols-[minmax(0,1.6fr)_minmax(0,0.8fr)_minmax(0,1fr)]">
        <div className="relative min-w-0 sm:col-span-2 xl:col-span-1">
          <label htmlFor="room-search" className="sr-only">Tìm tên/mã phòng</label>
          <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" className="pointer-events-none absolute left-3.5 top-3 h-5 w-5 stroke-current text-pororo-ink/65" strokeWidth="1.8" strokeLinecap="round"><circle cx="10.5" cy="10.5" r="6.5" /><path d="m16 16 4 4" /></svg>
          <Input id="room-search" name="room-search" autoComplete="off" value={search} maxLength={100} placeholder="Tìm tên/mã phòng…" className="pl-11" onChange={(event) => { setSearch(event.target.value); setMenu(null); }} />
        </div>
        <label className="min-w-0 space-y-2 text-sm font-semibold"><span className="block">Trạng thái</span>
          <Select aria-label="Lọc trạng thái" value={query.status} onChange={(event) => changeQuery({ status: event.target.value as RoomStatus | "", offset: 0 })}>
            <option value="">Tất cả</option><option value="active">Hoạt động</option><option value="inactive">Ngừng hoạt động</option>
          </Select>
        </label>
        <label className="min-w-0 space-y-2 text-sm font-semibold"><span className="block">Sắp xếp theo</span>
          <Select name="room-sort" aria-label="Sắp xếp theo" value={query.sort} onChange={(event) => changeQuery({ sort: event.target.value as Query["sort"], offset: 0 })}>
            {Object.entries(sortOptions).map(([value, option]) => <option key={value} value={value}>{option.label}</option>)}
          </Select>
        </label>
      </div>
      <p className="border-b border-pororo-border px-4 py-2 text-xs text-pororo-ink/70 sm:hidden">Vuốt ngang để xem thêm thông tin</p>
      <DataTable caption="Danh sách phòng học" columns={roomColumns}>
        {!loading && !error && rooms.map((item, index) => <tr key={item.id} className={`${tableStyles.row} [&>td]:align-middle`}>
          <td className={`${tableStyles.indexCell} lg:py-2`}>{query.offset + index + 1}</td>
          <td className={`${tableStyles.cell} lg:py-2`}><p className="break-words font-semibold text-pororo-ink">{item.name}</p></td>
          <td className={`${tableStyles.cell} whitespace-nowrap tabular-nums lg:py-2`}>{item.capacity} học viên</td>
          <td className={`${tableStyles.cell} lg:py-2`}>
            <span className={`inline-flex items-center gap-2 whitespace-nowrap rounded-full px-3 py-1 text-xs font-semibold ${item.status === "active" ? "bg-green-100 text-green-800" : "bg-slate-100 text-slate-600"}`}>
              <span aria-hidden="true" className={`h-2 w-2 shrink-0 rounded-full ${item.status === "active" ? "bg-green-600" : "bg-slate-500"}`} />
              {statusLabels[item.status]}
            </span>
          </td>
          <td className={`${tableStyles.actionCell} lg:py-2`}><ActionMenuTrigger aria-label={`Thao tác ${item.name}`} aria-expanded={menu?.item.id === item.id} aria-controls={menu?.item.id === item.id ? "room-row-actions" : undefined} onClick={(event) => setMenu(menu?.item.id === item.id ? null : { item, anchor: event.currentTarget })} /></td>
        </tr>)}
        {(loading || error || rooms.length === 0) && <tr><td colSpan={roomColumns.length} className="px-5 py-16 text-center">
          {loading ? <p role="status">Đang tải phòng học...</p> : error ? <><p role="alert" className="mb-4 text-red-700">{error}</p><Button variant="secondary" onClick={() => refresh()}>Thử lại</Button></> : <><p className="font-semibold">Không tìm thấy phòng học phù hợp.</p><p className="mt-2 text-pororo-ink/70">Thử tìm tên phòng hoặc chọn bộ lọc khác.</p></>}
        </td></tr>}
      </DataTable>
      <Pagination page={Math.floor(query.offset / query.limit) + 1} pageSize={query.limit} total={total} itemCount={rooms.length} loading={loading} disabled={loading || Boolean(error)} ariaLabel="Phân trang phòng học" onPageChange={(page) => changeQuery({ offset: (page - 1) * query.limit })} onPageSizeChange={(limit) => changeQuery({ limit, offset: 0 })} />
    </section>
    {menu && <ActionMenu id="room-row-actions" ariaLabel={`Thao tác ${menu.item.name}`} anchor={menu.anchor} onClose={closeMenu} items={[
      { id: "details", label: "Xem chi tiết", onSelect: () => void open("details", menu.item) },
      { id: "form", label: "Chỉnh sửa", onSelect: () => void open("form", menu.item) },
      { id: "delete", label: "Xóa phòng học", danger: true, onSelect: () => void open("delete", menu.item) },
    ]} />}
    {modal && (modal.loading || modal.error) ? <Modal title={modal.kind === "details" ? "Chi tiết phòng học" : modal.kind === "delete" ? "Xóa phòng học?" : "Chỉnh sửa phòng học"} onClose={closeModal} footer={<Button variant="secondary" onClick={closeModal}>Đóng</Button>}>
      {modal.loading ? <p role="status">Đang tải thông tin phòng học...</p> : <p role="alert" className="text-sm text-red-700">{modal.error}</p>}
    </Modal> : modal?.kind === "form" ? <RoomFormModal key={modal.id ?? "new"} item={modal.item} onClose={closeModal} onSave={saveRoom} /> : modal?.item && <>
      {modal.kind === "details" && <RoomDetailModal item={modal.item} onClose={closeModal} />}
      {modal.kind === "delete" && <RoomDeleteModal item={modal.item} onClose={closeModal} onDelete={deleteRoom} />}
    </>}
    {toast && <div role="status" className="pointer-events-none fixed bottom-5 right-5 z-[70] max-w-[calc(100vw-2.5rem)] rounded-xl border border-pororo-border bg-white px-5 py-3 text-sm font-semibold shadow-lg">{toast}</div>}
  </section>;
}
