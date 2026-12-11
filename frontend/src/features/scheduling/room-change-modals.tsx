"use client";

// Room change and room-change history dialogs for one class session.
// Data access is injected, so the Preview can use sample data and the official screen can pass
// `PATCH /class-sessions/{id}/room`, `GET /scheduling/room-options` and `GET /class-sessions/{id}/room-changes`.

import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/form-controls";
import { FormField } from "@/components/ui/form-field";
import { Modal } from "@/components/ui/modal";
import { ApiError } from "@/lib/api/admin-api";
import {
  formatDate, formatDateTime, roomReason, shiftLabels, weekdayLabel,
  type RoomChange, type RoomChangeBody, type RoomOption, type RoomOptions, type WeekSession,
} from "./schedule-utils";

export type RoomChangeSession = Pick<WeekSession, "id" | "class_id" | "class_name" | "teacher_name" | "session_date" | "shift_code" | "room_id" | "room_name" | "status">;
/** Identifies the slot for `GET /scheduling/room-options?purpose=room_change`. */
export type RoomChangeSlot = Pick<RoomChangeSession, "id" | "class_id" | "session_date" | "shift_code">;

const infoClass = "rounded-xl border border-pororo-border bg-pororo-header p-4 text-sm";
const errorClass = "rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800";
const hintClass = "text-xs text-pororo-ink/75";
const REASON_MIN = 5;
const REASON_MAX = 500;

function failure(error: unknown, fallback: string): string {
  return error instanceof Error ? error.message : fallback;
}

function SessionSummary({ session, extra }: { session: RoomChangeSession; extra?: [string, string][] }) {
  const rows: [string, string][] = [
    ["Lớp", session.class_name],
    ["Giáo viên", session.teacher_name],
    ["Ngày học", `${weekdayLabel(session.session_date)} · ${formatDate(session.session_date)}`],
    ["Ca học", shiftLabels[session.shift_code]],
    ...(extra ?? []),
  ];
  return <dl className={`${infoClass} grid gap-x-6 gap-y-3 sm:grid-cols-2`}>
    {rows.map(([label, value]) => <div key={label}><dt className="text-xs text-pororo-ink/75">{label}</dt><dd className="mt-0.5 font-semibold">{value}</dd></div>)}
  </dl>;
}

function RoomRow({ item, name, checked, onPick }: { item: RoomOption; name: string; checked: boolean; onPick: () => void }) {
  const tone = !item.available
    ? "cursor-not-allowed border-pororo-border bg-pororo-content text-pororo-ink/70"
    : checked ? "cursor-pointer border-pororo-active bg-pororo-hover" : "cursor-pointer border-pororo-border bg-white hover:bg-pororo-hover/50";
  return <label className={`flex flex-wrap items-center gap-x-3 gap-y-1 rounded-lg border px-3 py-2.5 text-sm ${tone}`}>
    <input type="radio" name={name} value={item.room_id} checked={checked} disabled={!item.available} onChange={onPick} className="h-4 w-4 accent-pororo-active" />
    <span className="font-semibold">{item.room_name}</span>
    <span>{item.capacity} chỗ</span>
    <span className={`basis-full pl-7 text-xs sm:ml-auto sm:basis-auto sm:pl-0 ${item.available ? "font-semibold text-pororo-active" : ""}`}>{item.available ? "Có thể chọn" : roomReason(item)}</span>
  </label>;
}

/**
 * Staff room change, including the existing Admin exception after start. Only the room of this session changes; the request
 * carries `expected_room_id`, so a change made by someone else in the meantime is rejected with 409.
 * `loadOptions` must be stable (wrap it in useCallback); a new `session.room_id` reloads the options.
 */
export function RoomChangeModal({ session, loadOptions, submit, onReload, onChanged, onClose, exception = false }: {
  session: RoomChangeSession;
  exception?: boolean;
  loadOptions: (slot: RoomChangeSlot, signal: AbortSignal) => Promise<RoomOptions>;
  submit: (session: RoomChangeSession, body: RoomChangeBody) => Promise<RoomChangeSession>;
  onReload: () => void;
  onChanged: (updated: RoomChangeSession, previousRoomName: string) => void;
  onClose: () => void;
}) {
  const [selected, setSelected] = useState("");
  const [reason, setReason] = useState("");
  const [reasonError, setReasonError] = useState("");
  const [busy, setBusy] = useState(false);
  const submitting = useRef(false);
  const [notice, setNotice] = useState<{ text: string; action?: "reload" | "retry" } | null>(null);
  const [reload, setReload] = useState(0);
  const [options, setOptions] = useState<RoomOptions | null>(null);
  const [optionsKey, setOptionsKey] = useState("");
  const [optionsError, setOptionsError] = useState("");

  const { id, class_id: classId, session_date: sessionDate, shift_code: shiftCode, room_id: roomId } = session;
  const loading = optionsKey !== `${id}|${roomId}|${reload}`;

  useEffect(() => {
    const controller = new AbortController();
    const key = `${id}|${roomId}|${reload}`;
    loadOptions({ id, class_id: classId, session_date: sessionDate, shift_code: shiftCode }, controller.signal).then((result) => {
      if (controller.signal.aborted) return;
      setOptions(result);
      setOptionsError("");
      setOptionsKey(key);
    }).catch((error: unknown) => {
      if (controller.signal.aborted) return;
      setOptions(null);
      setOptionsError(failure(error, "Không tải được tình trạng phòng"));
      setOptionsKey(key);
    });
    return () => controller.abort();
  }, [loadOptions, id, classId, sessionDate, shiftCode, roomId, reload]);

  const items = !loading && options ? options.items : [];
  const freeRooms = items.filter((item) => item.available);
  const blockedRooms = items.filter((item) => !item.available);
  const chosen = freeRooms.find((item) => item.room_id === selected);
  const slotIssue = !loading && options && !options.slot_valid ? options.slot_detail ?? "Buổi học này không thể đổi phòng" : "";
  const trimmed = reason.trim();
  const canConfirm = !busy && !loading && !slotIssue && Boolean(chosen) && trimmed.length >= REASON_MIN && trimmed.length <= REASON_MAX;
  const staleChoice = !loading && Boolean(selected) && !chosen;
  const noticeRef = useRef<HTMLDivElement>(null);
  const staleRef = useRef<HTMLParagraphElement>(null);

  // The modal body scrolls; bring a new error or a stale room choice into view so it is never hidden.
  useEffect(() => { if (notice) noticeRef.current?.scrollIntoView({ block: "nearest" }); }, [notice]);
  useEffect(() => { if (staleChoice) staleRef.current?.scrollIntoView({ block: "nearest" }); }, [staleChoice]);

  function reloadData() {
    setNotice(null);
    onReload();
    setReload((value) => value + 1);
  }

  async function confirm() {
    if (submitting.current) return;
    if (!chosen) { setNotice({ text: "Chọn phòng mới cho buổi học." }); return; }
    if (trimmed.length < REASON_MIN || trimmed.length > REASON_MAX) { setReasonError(`Lý do cần từ ${REASON_MIN} đến ${REASON_MAX} ký tự.`); return; }
    submitting.current = true;
    setBusy(true);
    setNotice(null);
    try {
      const updated = await submit(session, { room_id: chosen.room_id, expected_room_id: session.room_id, reason: trimmed });
      onChanged(updated, session.room_name);
    } catch (error) {
      // The chosen room and the reason stay in the form for every failure.
      if (error instanceof ApiError && error.status === 409) setNotice({ text: `${error.message}. Tải lại để xem phòng hiện tại và tình trạng phòng mới nhất; lý do đã nhập được giữ nguyên.`, action: "reload" });
      else if (error instanceof ApiError && error.status === 503) setNotice({ text: `${error.message}. Lựa chọn và lý do vẫn được giữ.`, action: "retry" });
      else if (error instanceof ApiError && error.status === 422) setNotice({ text: `Dữ liệu chưa hợp lệ: ${error.message}` });
      else setNotice({ text: failure(error, "Không đổi được phòng") });
    } finally {
      submitting.current = false;
      setBusy(false);
    }
  }

  return <Modal title="Đổi phòng buổi học" busy={busy} onClose={onClose} footer={<>
    <Button variant="secondary" disabled={busy} onClick={onClose}>Hủy</Button>
    <Button disabled={!canConfirm} onClick={confirm}>{busy ? "Đang đổi phòng..." : "Xác nhận đổi phòng"}</Button>
  </>}>
    <div className="space-y-5 text-sm">
      <SessionSummary session={session} extra={[
        ["Phòng hiện tại", session.room_name],
      ]} />
      <p className={hintClass}>Chỉ phòng của buổi này thay đổi. Ngày, ca, giáo viên, trạng thái buổi và lịch sử cũ được giữ nguyên; lần đổi được ghi vào lịch sử đổi phòng.</p>

      {exception && <p role="status" className={infoClass}>Ngoại lệ Admin: đổi phòng sau giờ bắt đầu. Lý do và thời điểm thực hiện được lưu vào lịch sử.</p>}
      {slotIssue && <p role="alert" className={errorClass}>{slotIssue}</p>}
      {optionsError && <div role="alert" className={`${errorClass} flex flex-wrap items-center justify-between gap-3`}><p>{optionsError}</p><Button variant="secondary" onClick={() => setReload((value) => value + 1)}>Thử lại</Button></div>}

      {!slotIssue && !optionsError && <fieldset className="space-y-2" disabled={busy}>
        <legend className="flex w-full flex-wrap items-baseline justify-between gap-2">
          <span className="font-semibold">Phòng mới<span aria-hidden="true" className="ml-1 text-red-700">*</span></span>
          {!loading && <span className={hintClass}>{freeRooms.length}/{items.length} phòng có thể chọn</span>}
        </legend>
        {loading && <p role="status" className="rounded-lg border border-pororo-border p-3">Đang tải tình trạng phòng...</p>}
        {staleChoice && <p ref={staleRef} role="status" className={errorClass}>Phòng đã chọn trước đó không còn khả dụng; hãy chọn phòng khác.</p>}
        {!loading && freeRooms.length === 0 && <p className="rounded-lg border border-pororo-border p-3">Không có phòng trống đủ sức chứa vào ngày và ca này.</p>}
        {freeRooms.length > 0 && <div className="space-y-2" role="group" aria-label="Có thể chọn">
          <p className="text-xs font-bold uppercase tracking-wide text-pororo-ink/75">Có thể chọn</p>
          {freeRooms.map((item) => <RoomRow key={item.room_id} item={item} name={`room-${session.id}`} checked={selected === item.room_id} onPick={() => { setSelected(item.room_id); setNotice(null); }} />)}
        </div>}
        {blockedRooms.length > 0 && <div className="space-y-2 pt-2" role="group" aria-label="Không thể chọn">
          <p className="text-xs font-bold uppercase tracking-wide text-pororo-ink/75">Không thể chọn</p>
          {blockedRooms.map((item) => <RoomRow key={item.room_id} item={item} name={`room-${session.id}`} checked={false} onPick={() => undefined} />)}
        </div>}
      </fieldset>}

      <FormField id={`room-change-reason-${session.id}`} label="Lý do đổi phòng" required error={reasonError}>
        <Textarea id={`room-change-reason-${session.id}`} rows={3} value={reason} disabled={busy}
          placeholder="Ví dụ: Máy chiếu phòng P102 hỏng"
          aria-invalid={Boolean(reasonError)} aria-describedby={`room-change-reason-${session.id}-count${reasonError ? ` room-change-reason-${session.id}-error` : ""}`}
          onChange={(event) => { setReason(event.target.value); setReasonError(""); }} />
        <p id={`room-change-reason-${session.id}-count`} className={`text-right ${hintClass}`}>{trimmed.length}/{REASON_MAX} ký tự · tối thiểu {REASON_MIN}</p>
      </FormField>

      {notice && <div ref={noticeRef} role="alert" className={`${errorClass} flex flex-wrap items-center justify-between gap-3`}>
        <p>{notice.text}</p>
        {notice.action === "reload" && <Button variant="secondary" disabled={busy} onClick={reloadData}>Tải lại dữ liệu</Button>}
        {notice.action === "retry" && <Button variant="secondary" disabled={busy} onClick={confirm}>Thử lại</Button>}
      </div>}
    </div>
  </Modal>;
}

/** Read-only room-change history of one session, newest first. `loadHistory` must be stable. */
export function RoomHistoryModal({ session, loadHistory, onClose }: {
  session: RoomChangeSession;
  loadHistory: (sessionId: string, signal: AbortSignal) => Promise<RoomChange[]>;
  onClose: () => void;
}) {
  const [items, setItems] = useState<RoomChange[]>([]);
  const [loadedKey, setLoadedKey] = useState("");
  const [error, setError] = useState("");
  const [reload, setReload] = useState(0);
  const { id } = session;
  const loading = loadedKey !== `${id}|${reload}`;

  useEffect(() => {
    const controller = new AbortController();
    const key = `${id}|${reload}`;
    loadHistory(id, controller.signal).then((result) => {
      if (controller.signal.aborted) return;
      setItems(result);
      setError("");
      setLoadedKey(key);
    }).catch((reason: unknown) => {
      if (controller.signal.aborted) return;
      setItems([]);
      setError(failure(reason, "Không tải được lịch sử đổi phòng"));
      setLoadedKey(key);
    });
    return () => controller.abort();
  }, [loadHistory, id, reload]);

  return <Modal title="Lịch sử đổi phòng" onClose={onClose} footer={<Button variant="secondary" onClick={onClose}>Đóng</Button>}>
    <div className="space-y-4 text-sm" aria-busy={loading}>
      <SessionSummary session={session} extra={[["Phòng hiện tại", session.room_name]]} />
      {loading && <p role="status" className="rounded-lg border border-pororo-border p-4">Đang tải lịch sử đổi phòng...</p>}
      {!loading && error && <div role="alert" className={`${errorClass} flex flex-wrap items-center justify-between gap-3`}><p>{error}</p><Button variant="secondary" onClick={() => setReload((value) => value + 1)}>Thử lại</Button></div>}
      {!loading && !error && items.length === 0 && <p className="rounded-lg border border-pororo-border p-4 text-pororo-ink/80">Buổi học này chưa đổi phòng lần nào.</p>}
      {!loading && !error && items.length > 0 && <>
        <p className={hintClass}>{items.length} lần đổi phòng · mới nhất ở trên</p>
        <ol className="divide-y divide-pororo-border overflow-hidden rounded-xl border border-pororo-border" aria-label="Các lần đổi phòng">
          {items.map((item) => <li key={item.id} className={`space-y-1.5 px-4 py-3 ${item.is_exception ? "border-l-4 border-l-pororo-accent bg-pororo-content" : ""}`}>
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <time dateTime={item.changed_at} className="font-semibold">{formatDateTime(item.changed_at)}</time>
              {item.is_exception && <span className="text-xs font-bold">Ngoại lệ Admin · đổi sau giờ bắt đầu</span>}
            </div>
            <p><span className="text-pororo-ink/80">{item.old_room_name}</span><span aria-hidden="true"> → </span><span className="sr-only"> sang </span><span className="font-semibold">{item.new_room_name}</span></p>
            <p className="text-pororo-ink/80">Người thực hiện: {item.changed_by_name}</p>
            <p className="whitespace-pre-wrap break-words">Lý do: {item.reason}</p>
          </li>)}
        </ol>
      </>}
      <p className={hintClass}>Lịch sử chỉ để xem; không thể sửa hoặc xóa.</p>
    </div>
  </Modal>;
}
