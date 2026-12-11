"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, apiRequest } from "@/lib/api/admin-api";
import { errorMessage } from "@/components/shared/portal-shared";
import { Button } from "@/components/ui/button";
import { DataTable } from "@/components/ui/data-table";
import { Input } from "@/components/ui/form-controls";
import { ConfirmDialog } from "@/components/ui/modal";
import { tableStyles } from "@/components/ui/styles";
import { AccountAvatar } from "@/features/admin/account-ui";
import { ProgressBar, DropoutBadge } from "@/features/learning-results/result-ui";
import { SessionBadge, SessionSummary } from "@/features/scheduling/admin-session-ui";
import { formatDate, shiftLabels, type ManagedSession } from "@/features/scheduling/schedule-utils";

export type AttendanceLeaveGuard = (proceed: () => void) => void;
type Status = "present" | "absent" | "excused";
type Mark = { status: Status; note: string | null };
type SavedMark = Mark & { student_id: string; session_id: string };
type Student = { is_dropped_out: boolean; student_id: string; student_name: string; attendance: Mark | null };
type Row = Student & { draft: { status: Status | ""; note: string }; error: string; conflict: boolean };
type Roster = { items: Student[]; total: number; can_mark: boolean; mark_block_reason: string | null; can_confirm: boolean; confirm_block_reason: string | null };
type Snapshot = { key: string; session: ManagedSession | null; roster: Roster | null; rows: Row[]; removed: Row[]; error: string };
const statuses: readonly { value: Status; label: string; tone: string }[] = [
  { value: "present", label: "Có mặt", tone: "bg-green-100! text-green-800! ring-green-700" },
  { value: "absent", label: "Vắng", tone: "bg-red-100! text-red-800! ring-red-700" },
  { value: "excused", label: "Có phép", tone: "bg-amber-100! text-amber-800! ring-amber-700" },
];
const label = (status: Status) => statuses.find((item) => item.value === status)?.label;
const note = (value: string | null | undefined) => value?.trim() || null;
const same = (a: Mark | null, b: Mark | null) => a?.status === b?.status && note(a?.note) === note(b?.note);
const draftMark = (row: Row): Mark | null => row.draft.status ? { status: row.draft.status, note: note(row.draft.note) } : null;
const dirty = (row: Row) => row.draft.status !== (row.attendance?.status ?? "") || note(row.draft.note) !== note(row.attendance?.note);
const initialRow = (student: Student): Row => ({ ...student, draft: { status: student.attendance?.status ?? "", note: student.attendance?.note ?? "" }, error: "", conflict: false });
const columns = [{ key: "index", label: "STT", className: "w-12 text-center" }, { key: "student", label: "Học viên", className: "min-w-48" }, { key: "mark", label: "Điểm danh", className: "min-w-64" }, { key: "note", label: "Ghi chú", className: "min-w-56" }, { key: "action", label: "Thao tác", className: "text-center whitespace-nowrap" }];

function reconcile(previous: Snapshot, roster: Roster): Pick<Snapshot, "rows" | "removed"> {
  const old = new Map([...previous.removed, ...previous.rows].map((row) => [row.student_id, row]));
  const ids = new Set(roster.items.map((row) => row.student_id));
  return {
    rows: roster.items.map((student) => {
      const baseline = old.get(student.student_id);
      const fresh = initialRow(student);
      if (!baseline || !dirty(baseline) || same(draftMark(baseline), student.attendance)) return fresh;
      const conflict = baseline.conflict || !same(baseline.attendance, student.attendance);
      return { ...fresh, draft: baseline.draft, conflict, error: conflict ? "Dữ liệu đã lưu đã thay đổi. Hãy chọn cách xử lý bản nháp." : baseline.error };
    }),
    removed: Array.from(old.values()).filter((row) => !ids.has(row.student_id) && dirty(row)),
  };
}

export default function AttendanceEditor({ token, sessionId, expectedClassId, onLoaded, onConfirmed, onLeaveGuardChange, onWorkingChange }: {
  token: string; sessionId: string; expectedClassId: string;
  onLoaded: (session: ManagedSession) => void; onConfirmed: (session: ManagedSession) => void;
  onLeaveGuardChange: (guard: AttendanceLeaveGuard | null) => void;
  onWorkingChange: (working: boolean) => void;
}) {
  const [revision, setRevision] = useState(0);
  const [snapshot, setSnapshot] = useState<Snapshot>({ key: "", session: null, roster: null, rows: [], removed: [], error: "" });
  const [savingIds, setSavingIds] = useState<string[]>([]);
  const [confirming, setConfirming] = useState(false);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [confirmError, setConfirmError] = useState("");
  const [message, setMessage] = useState<{ text: string; error: boolean } | null>(null);
  const [uncertain, setUncertain] = useState(false);
  const [editingConfirmed, setEditingConfirmed] = useState(false);
  const [discard, setDiscard] = useState<{ proceed: () => void; clearAll?: boolean } | null>(null);
  const [now, setNow] = useState(() => Date.now());
  const busy = useRef(false);
  const alive = useRef(true);
  const callbacks = useRef({ onLoaded, onConfirmed });
  const reviewRequested = useRef(false);
  useEffect(() => { callbacks.current = { onLoaded, onConfirmed }; }, [onLoaded, onConfirmed]);
  const key = `${token}|${sessionId}|${revision}`;
  const loading = snapshot.key !== key;
  const session = snapshot.session;
  const rows = snapshot.rows;
  const changes = rows.filter(dirty);
  const invalidChanges = changes.filter((row) => !row.draft.status || row.draft.note.trim().length > 500 || row.conflict);
  const hasDrafts = changes.length > 0 || snapshot.removed.length > 0;
  const working = savingIds.length > 0 || confirming;
  useEffect(() => { onWorkingChange(working); return () => onWorkingChange(false); }, [working, onWorkingChange]);
  const counts = { present: 0, absent: 0, excused: 0, missing: 0 };
  const savedCounts = { present: 0, absent: 0, excused: 0 };
  for (const row of rows) {
    if (row.draft.status) counts[row.draft.status]++; else counts.missing++;
    if (row.attendance) savedCounts[row.attendance.status]++;
  }
  const saved = savedCounts.present + savedCounts.absent + savedCounts.excused;
  const canMark = snapshot.roster?.can_mark === true && session?.class_status !== "completed" && session?.class_status !== "pending" && session?.status !== "cancelled" && now >= Date.parse(`${session?.session_date}T${session?.start_time}+07:00`);
  const markReason = session?.status === "cancelled" ? "Buổi học đã hủy; không được điểm danh."
    : session?.class_status === "completed" ? "Lớp đã kết thúc và khóa tổng kết; chỉ được tra cứu điểm danh."
      : session?.class_status === "pending" ? "Lớp đang Chờ mở; chưa được điểm danh."
        : session && now < Date.parse(`${session.session_date}T${session.start_time}+07:00`) ? "Chưa đến giờ bắt đầu buổi học; chưa được điểm danh."
          : snapshot.roster?.mark_block_reason ?? "Chưa có đủ điều kiện thao tác từ Backend; hãy đối chiếu dữ liệu server.";
  const editable = canMark && (!session?.confirmed_at || editingConfirmed) && !loading && !snapshot.error && !uncertain;
  const confirmReason = session?.confirmed_at ? "Buổi học đã xác nhận; không cần xác nhận lại."
    : loading || snapshot.error ? "Cần tải được dữ liệu và điều kiện xác nhận từ Backend."
      : uncertain ? "Cần đối chiếu dữ liệu server trước khi tiếp tục."
        : working ? "Đang xử lý lưu điểm danh hoặc xác nhận."
          : hasDrafts ? "Hãy lưu hoặc xử lý hết thay đổi chưa lưu trước khi xác nhận."
            : saved !== rows.length ? `Còn ${rows.length - saved} học viên chưa lưu điểm danh.`
              : snapshot.roster?.can_confirm !== true ? snapshot.roster?.confirm_block_reason ?? "Chưa đủ điều kiện xác nhận; hãy tải lại dữ liệu." : null;

  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 30_000);
    return () => window.clearInterval(timer);
  }, []);
  useEffect(() => {
    if (working) return;
    const controller = new AbortController();
    Promise.all([
      apiRequest<Roster>(token, `/class-sessions/${encodeURIComponent(sessionId)}/attendance`, { signal: controller.signal }),
      apiRequest<ManagedSession>(token, `/class-sessions/${encodeURIComponent(sessionId)}`, { signal: controller.signal }),
    ]).then(([roster, session]) => {
      if (controller.signal.aborted || busy.current) return;
      if (expectedClassId && session.class_id !== expectedClassId) throw new Error("Buổi học không thuộc lớp trên đường dẫn. Vui lòng chọn lại đúng lớp và buổi học.");
      setSnapshot((previous) => ({ key, session, roster, ...reconcile(previous, roster), error: "" }));
      if (reviewRequested.current) { setUncertain(false); reviewRequested.current = false; }
      callbacks.current.onLoaded(session);
    }).catch((cause: unknown) => {
      if (!controller.signal.aborted && !busy.current) setSnapshot((previous) => ({ ...previous, key, error: errorMessage(cause) }));
    });
    return () => controller.abort();
  }, [token, sessionId, revision, expectedClassId, key, working]);
  useEffect(() => {
    if (!session || session.confirmed_at || session.class_status !== "ongoing" || session.status === "cancelled") return;
    const boundary = [session.start_time, session.end_time].map((time) => Date.parse(`${session.session_date}T${time}+07:00`)).find((time) => time > Date.now());
    const wait = boundary === undefined ? 0 : boundary - Date.now();
    if (wait <= 0 || wait > 2_147_483_000) return;
    const timer = window.setTimeout(() => { if (!busy.current) setRevision((value) => value + 1); }, wait + 500);
    return () => window.clearTimeout(timer);
  }, [session]);
  const requestLeave = useCallback<AttendanceLeaveGuard>((proceed) => {
    if (busy.current) { setMessage({ text: "Đang xử lý yêu cầu. Vui lòng chờ kết quả trước khi chuyển màn hình.", error: true }); return; }
    if (hasDrafts || uncertain) setDiscard({ proceed, clearAll: true }); else proceed();
  }, [hasDrafts, uncertain]);
  useEffect(() => {
    onLeaveGuardChange(hasDrafts || uncertain || working ? requestLeave : null);
    return () => onLeaveGuardChange(null);
  }, [onLeaveGuardChange, requestLeave, hasDrafts, uncertain, working]);
  useEffect(() => {
    if (!hasDrafts && !working && !uncertain) return;
    const warn = (event: BeforeUnloadEvent) => { event.preventDefault(); event.returnValue = ""; };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [hasDrafts, working, uncertain]);

  function change(id: string, patch: Partial<Row["draft"]>) {
    if (!editable || busy.current) return;
    setSnapshot((current) => ({ ...current, rows: current.rows.map((row) => row.student_id === id ? { ...row, draft: { ...row.draft, ...patch }, error: "" } : row) }));
  }
  function resolve(id: string, keep: boolean) {
    setSnapshot((current) => ({ ...current, rows: current.rows.map((row) => row.student_id !== id ? row : keep ? { ...row, conflict: false, error: "" } : initialRow(row)) }));
  }
  async function save(only?: string) {
    const submitted = only ? changes.filter((row) => row.student_id === only) : changes;
    if (!editable || busy.current || !submitted.length || submitted.length > 200 || submitted.some((row) => !row.draft.status || row.conflict || row.draft.note.trim().length > 500)) return;
    busy.current = true;
    const ids = submitted.map((row) => row.student_id);
    setSavingIds(ids); setMessage(null);
    const items = submitted.map((row) => ({ student_id: row.student_id, status: row.draft.status as Status, note: note(row.draft.note) }));
    try {
      const response = only
        ? { items: [await apiRequest<SavedMark>(token, `/class-sessions/${sessionId}/attendance/${only}`, { method: "PUT", body: JSON.stringify({ status: items[0].status, note: items[0].note }) })] }
        : await apiRequest<{ items: SavedMark[] }>(token, `/class-sessions/${sessionId}/attendance`, { method: "PUT", body: JSON.stringify({ items }) });
      if (!alive.current) return;
      const stored = new Map(response.items.map((row) => [row.student_id, row]));
      if (stored.size !== ids.length || response.items.some((row) => row.session_id !== sessionId || !ids.includes(row.student_id) || !statuses.some((status) => status.value === row.status)) || ids.some((id) => !stored.has(id))) throw new Error("Phản hồi lưu chưa đầy đủ; cần đối chiếu dữ liệu server trước khi lưu tiếp.");
      setSnapshot((current) => ({ ...current, rows: current.rows.map((row) => {
        const attendance = stored.get(row.student_id);
        return attendance ? initialRow({ ...row, attendance }) : row;
      }) }));
      setMessage({ text: `Cập nhật điểm danh thành công (${ids.length} học viên).`, error: false });
      setRevision((value) => value + 1);
    } catch (cause) {
      if (!alive.current) return;
      const text = cause instanceof ApiError && Array.isArray(cause.detail) ? cause.detail.map((detail: { loc?: (string | number)[]; msg: string }) => {
        const location = detail.loc ?? [];
        const index = location.indexOf("items");
        const student = index >= 0 ? submitted[Number(location[index + 1])] : only ? submitted[0] : undefined;
        return `${student?.student_name ?? "Lượt lưu điểm danh"}: ${detail.msg}`;
      }).join("; ") : errorMessage(cause);
      const unknown = !(cause instanceof ApiError) || cause.status >= 500;
      setUncertain(unknown);
      setMessage({ text: unknown ? `${text} Chưa xác định kết quả lưu; hãy đối chiếu dữ liệu server. Không gửi lại tự động.` : text, error: true });
      setSnapshot((current) => ({ ...current, rows: current.rows.map((row) => ids.includes(row.student_id) ? { ...row, error: text } : row) }));
    } finally {
      busy.current = false;
      if (alive.current) setSavingIds([]);
    }
  }
  async function confirm() {
    if (busy.current || confirmReason || !session) return;
    busy.current = true; setConfirming(true); setConfirmError("");
    try {
      const updated = await apiRequest<ManagedSession>(token, `/class-sessions/${sessionId}/confirm`, { method: "POST" });
      if (!alive.current) return;
      if (updated.id !== sessionId || !updated.confirmed_at) throw new Error("Phản hồi xác nhận chưa đầy đủ; cần đối chiếu dữ liệu server.");
      setSnapshot((current) => ({ ...current, session: updated }));
      callbacks.current.onConfirmed(updated); callbacks.current.onLoaded(updated);
      setEditingConfirmed(false); setConfirmOpen(false);
      setMessage({ text: "Đã xác nhận buổi học đã giảng dạy.", error: false });
      setRevision((value) => value + 1);
    } catch (cause) {
      if (!alive.current) return;
      setConfirmError(errorMessage(cause));
      if (!(cause instanceof ApiError) || cause.status >= 500) setUncertain(true);
    } finally { busy.current = false; if (alive.current) setConfirming(false); }
  }

  return <div className="space-y-4" aria-busy={loading || working}>
    {loading && <p role="status">Đang tải và đối chiếu điểm danh…</p>}
    {snapshot.error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-800">{snapshot.error}</p>}
    {message && <p role={message.error ? "alert" : "status"} className={`rounded-lg p-3 text-sm ${message.error ? "bg-red-50 text-red-800" : "bg-pororo-hover text-pororo-ink"}`}>{message.text}</p>}
    <div className="flex flex-wrap items-center gap-3">
      <Button variant="secondary" disabled={loading || working} onClick={() => { reviewRequested.current = true; setConfirmError(""); setRevision((value) => value + 1); }}>Đối chiếu dữ liệu server</Button>
      <p className="text-xs text-pororo-ink/75">Tải lại dữ liệu đã lưu và giữ bản nháp để đối chiếu.</p>
    </div>
    {session && <>
      <SessionSummary item={session} />
      <div className="flex flex-wrap items-center gap-3 text-sm">{session.confirmed_at ? <span className="rounded-full bg-purple-100 px-3 py-1 text-xs font-semibold text-purple-800">Đã xác nhận</span> : <SessionBadge item={session} at={now} />}<span>{session.makeup_for_session_id ? "Buổi học bù" : "Buổi chính khóa"}</span><span>{rows.length} học viên cần điểm danh</span></div>
      {session.confirmed_at && <p className="font-semibold text-purple-800">Buổi học đã xác nhận. Chỉnh sửa điểm danh khi được phép không yêu cầu xác nhận lại.</p>}
      {session.status === "completed" && !session.confirmed_at && <p className="text-sm text-amber-800">Bản ghi hoàn thành cũ chưa có xác nhận giảng dạy; cần Admin kiểm tra.</p>}
      {(!canMark || snapshot.error) && <p className="rounded-lg bg-amber-50 p-3 text-sm text-amber-800">{markReason}</p>}
      {session.confirmed_at && canMark && !editingConfirmed && <Button variant="secondary" disabled={working || loading || uncertain} onClick={() => setEditingConfirmed(true)}>Chỉnh sửa điểm danh</Button>}
      <div className="space-y-2">
        <p className="text-xs text-pororo-ink/75">{hasDrafts ? "Thống kê trạng thái đang nhập, bao gồm thay đổi chưa lưu." : "Thống kê theo dữ liệu đã lưu."}</p>
        <div className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
          {[['Có mặt', counts.present, 'bg-green-50 text-green-800'], ['Vắng mặt', counts.absent, 'bg-red-50 text-red-800'], ['Có phép', counts.excused, 'bg-amber-50 text-amber-800'], ['Chưa điểm danh', counts.missing, 'bg-pororo-header text-pororo-ink']].map(([name, count, tone]) => <p key={name} className={`rounded-lg px-4 py-3 ${tone}`}>{name}: <strong className="tabular-nums">{count}</strong></p>)}
        </div>
      </div>
      {snapshot.removed.length > 0 && <div role="alert" className="space-y-2 rounded-lg bg-amber-50 p-3 text-sm text-amber-800">
        <p>Học viên sau không còn trong danh sách Backend trả về. Bản nháp được giữ để tra cứu, không được gửi lưu:</p>
        {snapshot.removed.map((row) => <p key={row.student_id} className="whitespace-pre-wrap break-words">{row.student_name}: {row.draft.status ? label(row.draft.status) : "Chưa chọn"} · {row.draft.note || "Không có ghi chú"}</p>)}
        <Button variant="secondary" disabled={working} onClick={() => setDiscard({ proceed: () => setSnapshot((current) => ({ ...current, removed: [] })) })}>Bỏ bản nháp ngoài phạm vi</Button>
      </div>}
      <div className="overflow-hidden rounded-2xl border border-pororo-border bg-pororo-card">
        <div className="flex flex-wrap items-center justify-between gap-3 p-4 sm:p-5"><p className="text-sm font-semibold">Danh sách cần điểm danh · {rows.length} học viên</p>
          <Button variant="secondary" disabled={!editable || working || !rows.some((row) => !row.attendance && !row.draft.status)} onClick={() => setSnapshot((current) => ({ ...current, rows: current.rows.map((row) => !row.attendance && !row.draft.status ? { ...row, draft: { ...row.draft, status: "present" }, error: "" } : row) }))}>Đánh dấu có mặt cho học viên chưa điểm danh</Button>
        </div>
        <p className="px-4 pb-3 text-xs text-pororo-ink/75 sm:hidden">Cuộn ngang để xem ghi chú và nút Lưu.</p>
        <DataTable caption="Điểm danh học viên thuộc buổi giảng dạy" columns={columns}>
          {rows.map((row, index) => <tr key={row.student_id} className={dirty(row) ? "border-t border-pororo-border bg-amber-50" : tableStyles.row}>
            <td className={`${tableStyles.indexCell} align-middle`}>{index + 1}</td>
            <td className={tableStyles.cell}><div className="flex items-start gap-2"><AccountAvatar name={row.student_name} /><div className="min-w-0"><p className="break-words font-semibold">{row.student_name}</p>
              <DropoutBadge droppedOut={row.is_dropped_out} />
              <p className="mt-1 text-xs text-pororo-ink/75">{row.attendance ? `Đã lưu: ${label(row.attendance.status)}` : "Chưa điểm danh"}</p>
              <p className="mt-1 text-xs font-semibold" role="status">{savingIds.includes(row.student_id) ? "Đang lưu…" : row.error ? "Lưu thất bại" : dirty(row) ? "Có thay đổi chưa lưu" : row.attendance ? "Đã lưu" : ""}</p>
              {row.error && <p role="alert" className="mt-1 max-w-64 break-words text-xs text-red-800">{row.error}</p>}
              {row.conflict && <div className="mt-2 flex flex-wrap gap-2"><Button variant="secondary" disabled={working || loading} className="px-2 py-1 text-xs" onClick={() => resolve(row.student_id, false)}>Dùng dữ liệu đã lưu</Button><Button variant="secondary" disabled={working || loading} className="px-2 py-1 text-xs" onClick={() => resolve(row.student_id, true)}>Giữ bản đang nhập</Button></div>}
            </div></div></td>
            <td className={tableStyles.cell}><div role="radiogroup" aria-label={`Điểm danh ${row.student_name}`} className="flex gap-2" onKeyDown={(event) => {
              if (!editable || working || row.conflict || !["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown", "Home", "End"].includes(event.key)) return;
              event.preventDefault();
              const current = Math.max(0, statuses.findIndex((item) => item.value === row.draft.status));
              const next = event.key === "Home" ? 0 : event.key === "End" ? 2 : (current + (["ArrowRight", "ArrowDown"].includes(event.key) ? 1 : -1) + 3) % 3;
              change(row.student_id, { status: statuses[next].value });
              event.currentTarget.querySelectorAll<HTMLButtonElement>('[role="radio"]')[next]?.focus();
            }}>{statuses.map((status, position) => <Button key={status.value} role="radio" aria-checked={row.draft.status === status.value} tabIndex={row.draft.status === status.value || (!row.draft.status && position === 0) ? 0 : -1} variant="secondary" disabled={!editable || working || row.conflict} className={`whitespace-nowrap px-3 py-2 ${row.draft.status === status.value ? `ring-2 ring-inset ${status.tone}` : ""}`} onClick={() => change(row.student_id, { status: status.value })}>{status.label}</Button>)}</div></td>
            <td className={tableStyles.cell}><Input aria-label={`Ghi chú ${row.student_name}`} name={`attendance-note-${row.student_id}`} autoComplete="off" maxLength={500} disabled={!editable || working || row.conflict} value={row.draft.note} onChange={(event) => change(row.student_id, { note: event.target.value })} /></td>
            <td className={`${tableStyles.actionCell} align-middle`}><Button disabled={!editable || working || !dirty(row) || !row.draft.status || row.conflict || row.draft.note.trim().length > 500} onClick={() => save(row.student_id)}>{savingIds.includes(row.student_id) ? "Đang lưu…" : "Lưu"}</Button></td>
          </tr>)}
          {!rows.length && <tr><td colSpan={5} className="p-6 text-center text-pororo-ink/75">Không có học viên thuộc phạm vi cần điểm danh.</td></tr>}
        </DataTable>
      </div>
      <div className="space-y-3 rounded-xl border border-pororo-border bg-pororo-card p-4">
        <p className="text-sm" aria-live="polite">Đã lưu {saved}/{rows.length} học viên · Còn thiếu trạng thái {counts.missing} · Thay đổi chưa lưu {changes.length}</p>
        {rows.length > 0 && <ProgressBar rate={Math.min(100, saved / rows.length * 100)} label="Tiến độ điểm danh đã lưu" />}
        <div className="flex flex-wrap items-center gap-3"><Button disabled={!editable || working || changes.length === 0 || invalidChanges.length > 0 || changes.length > 200} onClick={() => save()}>Lưu hàng loạt ({changes.length})</Button>
          {!session.confirmed_at && <Button variant="secondary" disabled={Boolean(confirmReason)} onClick={() => { if (!confirmReason) { setConfirmError(""); setConfirmOpen(true); } }}>Xác nhận giảng dạy</Button>}
        </div>
        {invalidChanges.length > 0 && <p className="text-xs text-amber-800">Có {invalidChanges.length} bản nháp cần chọn trạng thái hoặc xử lý xung đột trước khi lưu hàng loạt.</p>}
        {changes.length > 200 && <p className="text-xs text-amber-800">API nhận tối đa 200 học viên mỗi lượt. Vui lòng lưu riêng để giảm số thay đổi trước khi lưu hàng loạt.</p>}
        {confirmReason && <p className="text-xs text-pororo-ink/75">{confirmReason}</p>}
      </div>
    </>}
    {confirmOpen && session && <ConfirmDialog title="Xác nhận giảng dạy" confirmLabel="Xác nhận đã giảng dạy" cancelLabel="Quay lại" confirmVariant="primary" busy={confirming} confirmDisabled={Boolean(confirmReason) || Boolean(confirmError)} onClose={() => setConfirmOpen(false)} onConfirm={confirm}>
      <div className="space-y-3 text-sm"><p className="font-semibold">{session.class_name} · {formatDate(session.session_date)}</p><p>{shiftLabels[session.shift_code]}</p><p>Đã lưu {saved}/{rows.length} học viên: {savedCounts.present} có mặt, {savedCounts.absent} vắng, {savedCounts.excused} có phép.</p><p>Tôi xác nhận đã hoàn thành buổi giảng dạy này. Backend sẽ kiểm tra lại phân công, thời gian và dữ liệu điểm danh đã lưu.</p>{confirmError && <p role="alert" className="text-red-800">{confirmError}</p>}{confirmReason && <p className="text-amber-800">{confirmReason}</p>}</div>
    </ConfirmDialog>}
    {discard && <ConfirmDialog title="Bỏ thay đổi chưa lưu?" confirmLabel="Bỏ thay đổi và tiếp tục" cancelLabel="Tiếp tục nhập" onClose={() => setDiscard(null)} onConfirm={() => {
      const { proceed, clearAll } = discard;
      if (clearAll) setSnapshot((current) => ({ ...current, rows: current.rows.map(initialRow), removed: [] }));
      setDiscard(null); proceed();
    }}>
      <p className="text-sm">Bạn còn bản nháp chưa lưu hoặc yêu cầu chưa xác định kết quả. Tiếp tục sẽ bỏ các bản nháp liên quan; dữ liệu Backend đã ghi nhận được giữ nguyên.</p>
    </ConfirmDialog>}
  </div>;
}
