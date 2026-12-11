"use client";

import { useId, useRef, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/form-controls";
import { FormField } from "@/components/ui/form-field";
import { Modal, ConfirmDialog } from "@/components/ui/modal";
import type { DataTableColumn } from "@/components/ui/data-table";
import { ApiError } from "@/lib/api/admin-api";

export type RoomStatus = "active" | "inactive";
export type Room = { id: string; name: string; capacity: number; status: RoomStatus; created_at: string; updated_at: string };
export type RoomInput = { name: string; capacity: number; status: RoomStatus };
export type SortField = "name" | "capacity" | "created_at";
type RoomForm = { name: string; capacity: string; status: RoomStatus };

export function roomError(error: unknown): string {
  const message = error instanceof Error ? error.message : "Không thể xử lý phòng học.";
  if (error instanceof ApiError && error.status === 401) return `Phiên đăng nhập không hợp lệ hoặc đã hết hạn. ${message}`;
  if (error instanceof ApiError && error.status === 403) return `Bạn không có quyền thực hiện thao tác này. ${message}`;
  return message;
}

export const statusLabels: Record<RoomStatus, string> = { active: "Hoạt động", inactive: "Ngừng hoạt động" };
export const roomColumns: DataTableColumn[] = [
  { key: "index", label: "STT", className: "w-16 min-w-16 whitespace-nowrap text-center" },
  { key: "name", label: "Tên/mã phòng", className: "w-[30%] min-w-48 whitespace-nowrap" },
  { key: "capacity", label: "Sức chứa", className: "w-[23%] min-w-36 whitespace-nowrap" },
  { key: "status", label: "Trạng thái", className: "w-[26%] min-w-48 whitespace-nowrap" },
  { key: "actions", label: "Thao tác", className: "w-28 min-w-28 whitespace-nowrap text-center" },
];
export const normalizeName = (name: string) => name.trim().replace(/\s+/g, " ");
const dateLabel = (value: string) => new Intl.DateTimeFormat("vi-VN", {
  dateStyle: "short", timeStyle: "short", timeZone: "Asia/Ho_Chi_Minh",
}).format(new Date(value));

export function RoomFormModal({ item, onClose, onSave, preview = false }: {
  item?: Room; onClose: () => void; onSave: (item: Room | undefined, data: RoomInput) => Promise<void>; preview?: boolean;
}) {
  const [initial] = useState<RoomForm>(() => ({ name: item?.name ?? "", capacity: item ? String(item.capacity) : "", status: item?.status ?? "active" }));
  const [form, setForm] = useState(initial);
  const [errors, setErrors] = useState<Partial<Record<"name" | "capacity", string>>>({});
  const [serverError, setServerError] = useState("");
  const [discard, setDiscard] = useState(false);
  const [busy, setBusy] = useState(false);
  const saving = useRef(false);
  const formRef = useRef<HTMLFormElement>(null);
  const formId = useId();

  function close() {
    if (saving.current) return;
    if (JSON.stringify(form) !== JSON.stringify(initial)) setDiscard(true);
    else onClose();
  }
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (saving.current) return;
    const name = normalizeName(form.name);
    const next: typeof errors = {};
    if (!name || Array.from(name).length > 100) next.name = "Nhập tên/mã phòng từ 1 đến 100 ký tự.";
    if (!/^\d+$/.test(form.capacity) || Number(form.capacity) < 1 || Number(form.capacity) > 2147483647) {
      next.capacity = "Nhập số nguyên từ 1 đến 2.147.483.647.";
    }
    setErrors(next);
    setServerError("");
    if (Object.keys(next).length) {
      window.requestAnimationFrame(() => formRef.current?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus());
      return;
    }
    saving.current = true;
    setBusy(true);
    try {
      await onSave(item, { name, capacity: Number(form.capacity), status: form.status });
    } catch (error) {
      setServerError(roomError(error));
      setBusy(false);
      saving.current = false;
    }
  }
  return <>
    <Modal title={item ? "Chỉnh sửa phòng học" : "Thêm phòng học"} busy={busy} onClose={close} footer={<>
      <Button variant="secondary" disabled={busy} onClick={close}>Hủy</Button>
      <Button type="submit" form={formId} disabled={busy}>{busy ? "Đang xử lý..." : item ? "Lưu thay đổi" : "Thêm phòng học"}</Button>
    </>}>
      <form id={formId} ref={formRef} noValidate onSubmit={submit} className="space-y-4">
        <fieldset disabled={busy} className="space-y-4">
          <FormField id="room-name" label="Tên/mã phòng" required error={errors.name}>
            <Input id="room-name" required maxLength={100} value={form.name} onChange={(event) => { setForm({ ...form, name: event.target.value }); setErrors({ ...errors, name: undefined }); setServerError(""); }} aria-invalid={Boolean(errors.name)} aria-describedby={errors.name ? "room-name-error" : undefined} />
          </FormField>
          <div className="grid gap-4 sm:grid-cols-2">
            <FormField id="room-capacity" label="Sức chứa" required error={errors.capacity}>
              <Input id="room-capacity" type="number" required min={1} max={2147483647} step={1} value={form.capacity} onChange={(event) => { setForm({ ...form, capacity: event.target.value }); setErrors({ ...errors, capacity: undefined }); setServerError(""); }} aria-invalid={Boolean(errors.capacity)} aria-describedby={errors.capacity ? "room-capacity-error" : undefined} />
            </FormField>
            <FormField id="room-status" label="Trạng thái">
              <Select id="room-status" value={form.status} onChange={(event) => { setForm({ ...form, status: event.target.value as RoomStatus }); setServerError(""); }}>
                <option value="active">Hoạt động</option><option value="inactive">Ngừng hoạt động</option>
              </Select>
            </FormField>
          </div>
        </fieldset>
        {serverError && <p role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{serverError}</p>}
        <p className="text-xs text-pororo-ink/70">Tên/mã phòng không trùng, kể cả tên đã xóa.{preview ? " Điều kiện sức chứa và trạng thái được mô phỏng trong Preview." : " Hệ thống kiểm tra điều kiện sức chứa và trạng thái khi lưu."}</p>
      </form>
    </Modal>
    {discard && <ConfirmDialog size="compact" title="Bỏ thay đổi chưa lưu?" onClose={() => setDiscard(false)} onConfirm={onClose} cancelLabel="Tiếp tục chỉnh sửa" confirmLabel="Bỏ thay đổi">
      <p className="text-sm leading-relaxed">Những thay đổi chưa được lưu. Bạn có muốn bỏ các thay đổi này?</p>
    </ConfirmDialog>}
  </>;
}

export function RoomDetailModal({ item, onClose, preview = false }: { item: Room; onClose: () => void; preview?: boolean }) {
  return <Modal title="Chi tiết phòng học" onClose={onClose} footer={<Button variant="secondary" onClick={onClose}>Đóng</Button>}>
    <div className="space-y-6 text-sm">
      <section className="space-y-3"><h3 className="font-bold">Thông tin phòng học</h3>
        <dl className="grid gap-3 sm:grid-cols-2"><div className="sm:col-span-2"><dt className="text-pororo-ink/70">Tên/mã phòng</dt><dd className="mt-1 font-semibold">{item.name}</dd></div>
          <div><dt className="text-pororo-ink/70">Sức chứa</dt><dd className="mt-1 font-semibold">{item.capacity} học viên</dd></div>
          <div><dt className="text-pororo-ink/70">Trạng thái</dt><dd className="mt-1 font-semibold">{statusLabels[item.status]}</dd></div></dl>
      </section>
      <section className="space-y-3 border-t border-pororo-border pt-5"><h3 className="font-bold">Thông tin quản lý</h3>
        <dl className="grid gap-3 sm:grid-cols-2"><div><dt className="text-pororo-ink/70">Ngày tạo</dt><dd className="mt-1">{dateLabel(item.created_at)}</dd></div>
          <div><dt className="text-pororo-ink/70">Cập nhật lần cuối</dt><dd className="mt-1">{dateLabel(item.updated_at)}</dd></div></dl>
      </section>
      {preview && <p className="text-xs text-pororo-ink/70">Dữ liệu minh họa, không lấy từ Backend.</p>}
    </div>
  </Modal>;
}

export function RoomDeleteModal({ item, onClose, onDelete, preview = false }: { item: Room; onClose: () => void; onDelete: (item: Room) => Promise<void>; preview?: boolean }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const saving = useRef(false);
  async function confirm() {
    if (saving.current) return;
    saving.current = true;
    setBusy(true);
    setError("");
    try {
      await onDelete(item);
    } catch (failure) {
      setError(roomError(failure));
      setBusy(false);
      saving.current = false;
    }
  }
  return <ConfirmDialog size="compact" title="Xóa phòng học?" busy={busy} onClose={onClose} onConfirm={confirm} confirmLabel={busy ? "Đang xử lý..." : "Xóa phòng học"}>
    <div className="space-y-3 text-sm leading-relaxed">
      <p>Bạn có muốn xóa phòng <strong>{item.name}</strong>?</p>
      <p>Đây là thao tác xóa mềm. Phòng sẽ ẩn khỏi danh sách; tên đã xóa vẫn được lưu và không thể dùng lại.</p>
      {error && <p role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-red-700">{error}</p>}
      {preview && <p className="text-xs text-pororo-ink/70">Preview chỉ mô phỏng kết quả, không gửi Backend.</p>}
    </div>
  </ConfirmDialog>;
}

