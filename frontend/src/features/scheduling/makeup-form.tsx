"use client";

import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/form-controls";
import { FormField } from "@/components/ui/form-field";
import { Modal } from "@/components/ui/modal";
import { ApiError, apiRequest } from "@/lib/api/admin-api";
import {
  formatDate, roomReason, shiftLabels, weekdayLabel, withoutPosition,
  type RoomOptions, type ShiftCode, type WeekSession,
} from "./schedule-utils";

/** The cancelled session that receives a make-up lesson. */
export type MakeupSource = Pick<WeekSession, "id" | "class_id" | "class_name" | "session_date" | "shift_code" | "room_name">;
type Notice = { text: string; retry?: boolean };

const errorClass = "rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800";
const hintClass = "text-xs text-pororo-ink/75";
const isDate = (value: string) => /^\d{4}-\d{2}-\d{2}$/.test(value);

function message(error: unknown, fallback: string): string {
  return error instanceof Error ? error.message : fallback;
}

/**
 * Make-up lessons may leave the weekday/shift and exceed the expected end date (D-05), but must
 * follow the teaching start date of an ongoing class, with a future free slot and remaining quota.
 * Picking a room reserves nothing; only "Lưu buổi bù" calls the write API.
 */
export function MakeupForm({ token, session, initialDate, today, onSaved, onClose, modal = false }: {
  token: string;
  session: MakeupSource;
  initialDate: string;
  today: string;
  onSaved: (created: WeekSession) => void;
  onClose: () => void;
  modal?: boolean;
}) {
  const [date, setDate] = useState(initialDate);
  const [shift, setShift] = useState<ShiftCode>(session.shift_code);
  const [roomId, setRoomId] = useState("");
  const [reload, setReload] = useState(0);
  const [options, setOptions] = useState<RoomOptions | null>(null);
  const [optionsKey, setOptionsKey] = useState("");
  const [optionsError, setOptionsError] = useState("");
  const [busy, setBusy] = useState(false);
  const submitting = useRef(false);
  const [notice, setNotice] = useState<Notice | null>(null);

  const validDate = isDate(date);
  const currentKey = `${date}|${shift}|${reload}`;
  const loading = validDate && optionsKey !== currentKey;

  useEffect(() => {
    if (!isDate(date)) return;
    const controller = new AbortController();
    const key = `${date}|${shift}|${reload}`;
    apiRequest<RoomOptions>(token, `/scheduling/room-options?${new URLSearchParams({
      class_id: session.class_id, session_date: date, shift_code: shift, purpose: "makeup",
    })}`, { signal: controller.signal }).then((result) => {
      if (controller.signal.aborted) return;
      setOptions(result);
      setOptionsError("");
      setOptionsKey(key);
    }).catch((error: unknown) => {
      if (controller.signal.aborted) return;
      setOptions(null);
      setOptionsError(message(error, "Không tải được tình trạng phòng"));
      setOptionsKey(key);
    });
    return () => controller.abort();
  }, [token, session.class_id, date, shift, reload]);

  const items = !loading && options ? options.items : [];
  const freeRooms = items.filter((item) => item.available);
  const blockedRooms = items.filter((item) => !item.available);
  const chosen = items.find((item) => item.room_id === roomId);
  const slotIssue = !loading && options && !options.slot_valid ? withoutPosition(options.slot_detail ?? "Không thể xếp học bù vào ngày và ca này") : "";
  const canSave = !busy && validDate && !loading && !optionsError && !slotIssue && Boolean(chosen?.available);

  async function save() {
    if (!canSave || submitting.current) return;
    submitting.current = true;
    setBusy(true);
    setNotice(null);
    try {
      const created = await apiRequest<WeekSession>(token, `/scheduling/sessions/${session.id}/makeup`, {
        method: "POST", body: JSON.stringify({ session_date: date, shift_code: shift, room_id: roomId }),
      });
      onSaved(created);
    } catch (error) {
      // The form keeps every value the user entered, whatever the failure.
      if (error instanceof ApiError && error.status === 409) {
        setNotice({ text: `${withoutPosition(error.message)}. Tình trạng phòng đã được tải lại; các lựa chọn của bạn vẫn được giữ.` });
        setReload((value) => value + 1);
      } else if (error instanceof ApiError && error.status === 422) {
        setNotice({ text: `Dữ liệu chưa hợp lệ: ${error.message}` });
      } else if (error instanceof ApiError && error.status === 503) {
        setNotice({ text: `${error.message}. Các lựa chọn của bạn vẫn được giữ.`, retry: true });
      } else {
        setNotice({ text: message(error, "Không lưu được buổi học bù") });
      }
    } finally {
      submitting.current = false;
      setBusy(false);
    }
  }

  const fieldId = `makeup-${session.id}`;
  const fields = <>
    <div className="text-sm">
      <p className="font-bold">Xếp học bù cho buổi đã hủy</p>
      <p className="mt-1">{session.class_name} · {weekdayLabel(session.session_date)} {formatDate(session.session_date)} · {shiftLabels[session.shift_code]} · Phòng {session.room_name}</p>
      <p className={`mt-1 ${hintClass}`}>Buổi bù được khác thứ, khác ca và nằm ngoài thời gian lớp. Vẫn phải chưa đến giờ bắt đầu, phòng hợp lệ, không trùng lịch và còn chỉ tiêu buổi.</p>
    </div>
    <div className="grid gap-4 sm:grid-cols-3">
      <FormField id={`${fieldId}-date`} label="Ngày học bù" required>
        <Input id={`${fieldId}-date`} type="date" min={today} value={date} disabled={busy} onChange={(event) => { setDate(event.target.value); setNotice(null); }} />
        {validDate && <p className={hintClass}>{weekdayLabel(date)} · {formatDate(date)}</p>}
      </FormField>
      <FormField id={`${fieldId}-shift`} label="Ca học bù" required>
        <Select id={`${fieldId}-shift`} value={shift} disabled={busy} onChange={(event) => { setShift(event.target.value as ShiftCode); setNotice(null); }}>
          {(Object.keys(shiftLabels) as ShiftCode[]).map((value) => <option key={value} value={value}>{shiftLabels[value]}</option>)}
        </Select>
      </FormField>
      <FormField id={`${fieldId}-room`} label="Phòng thực tế của buổi bù" required>
        <Select id={`${fieldId}-room`} value={roomId} disabled={busy || !validDate || loading || Boolean(optionsError)} aria-describedby={`${fieldId}-room-hint`} onChange={(event) => { setRoomId(event.target.value); setNotice(null); }}>
          <option value="">{!validDate ? "Chọn ngày trước" : loading ? "Đang kiểm tra phòng..." : "Chọn phòng"}</option>
          {freeRooms.length > 0 && <optgroup label="Có thể chọn">
            {freeRooms.map((item) => <option key={item.room_id} value={item.room_id}>{item.room_name} · {item.capacity} chỗ</option>)}
          </optgroup>}
          {blockedRooms.length > 0 && <optgroup label="Không thể chọn">
            {blockedRooms.map((item) => <option key={item.room_id} value={item.room_id} disabled>{item.room_name} · {item.capacity} chỗ — {roomReason(item)}</option>)}
          </optgroup>}
        </Select>
        <p id={`${fieldId}-room-hint`} className={hintClass}>
          {chosen && !chosen.available
            ? `Phòng ${chosen.room_name} hiện không thể chọn: ${roomReason(chosen)}. Hãy chọn phòng khác.`
            : !loading && options
              ? `${freeRooms.length}/${items.length} phòng có thể chọn. Phòng chỉ được giữ khi lưu.`
              : "Chọn phòng chưa giữ chỗ; phòng chỉ được giữ khi lưu buổi bù."}
        </p>
      </FormField>
    </div>
    {slotIssue && <p role="alert" className={errorClass}>{slotIssue}</p>}
    {optionsError && <div role="alert" className={`${errorClass} flex flex-wrap items-center justify-between gap-3`}><p>{optionsError}</p><Button variant="secondary" onClick={() => setReload((value) => value + 1)}>Thử lại</Button></div>}
  </>;
  const actions = <div className="flex flex-wrap gap-3">
      <Button disabled={!canSave} onClick={save}>{busy ? "Đang lưu..." : "Lưu buổi bù"}</Button>
      <Button variant="secondary" disabled={busy} onClick={onClose}>Đóng</Button>
    </div>;
  const noticeContent = notice && <div role="alert" className={`${errorClass} flex flex-wrap items-center justify-between gap-3`}>
      <p>{notice.text}</p>
      {notice.retry && <Button variant="secondary" disabled={busy} onClick={save}>Thử lại</Button>}
    </div>;
  return modal ? <Modal title="Xếp học bù" busy={busy} onClose={onClose} footer={actions}>{fields}{noticeContent}</Modal>
    : <div className="space-y-4 rounded-xl border border-pororo-border bg-pororo-content p-4" aria-busy={loading || busy} aria-label={`Xếp học bù cho buổi ${formatDate(session.session_date)}`}>{fields}{actions}{noticeContent}</div>;
}
