"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { apiRequest } from "@/lib/api/admin-api";
import { errorMessage, type Session } from "@/components/shared/portal-shared";
import { Select } from "@/components/ui/form-controls";
import { FormField } from "@/components/ui/form-field";
import { Button } from "@/components/ui/button";
import { formatDate, shiftLabels, type ManagedSession } from "@/features/scheduling/schedule-utils";
import AttendanceEditor, { type AttendanceLeaveGuard } from "./teacher-attendance-editor";
export type { AttendanceLeaveGuard } from "./teacher-attendance-editor";

export default function TeacherAttendance({ token, sessions, loadingSessions, sessionsError, initialClassId = "", initialSessionId = "", onConfirmed, onLeaveGuardChange, onSelectionChange, onReloadSessions }: {
  token: string; sessions: Session[]; loadingSessions: boolean; sessionsError: string;
  initialClassId?: string; initialSessionId?: string; onConfirmed: (session: Session) => void;
  onLeaveGuardChange: (guard: AttendanceLeaveGuard | null) => void;
  onSelectionChange: (classId: string, sessionId: string) => void;
  onReloadSessions: () => void;
}) {
  const [classId, setClassId] = useState(initialClassId);
  const [sessionId, setSessionId] = useState(initialSessionId);
  const [snapshot, setSnapshot] = useState<ManagedSession | null>(null);
  const [lookup, setLookup] = useState<{ id: string; name: string; error: string } | null>(null);
  const [lookupRevision, setLookupRevision] = useState(0);
  const [working, setWorking] = useState(false);
  const guard = useRef<AttendanceLeaveGuard | null>(null);
  const options = snapshot && !sessions.some((item) => item.id === snapshot.id) ? [snapshot, ...sessions] : sessions;
  const classOptions = new Map(options.map((item) => [item.class_id, item.class_name]));
  if (lookup?.id === classId && !lookup.error) classOptions.set(lookup.id, lookup.name);
  const selectedClass = classId || options.find((item) => item.id === sessionId)?.class_id || (sessionId ? "" : options[0]?.class_id ?? "");
  const classSessions = options.filter((item) => item.class_id === selectedClass);
  const currentId = sessionId || (loadingSessions ? "" : classSessions[0]?.id ?? "");
  const knownClass = options.some((item) => item.class_id === classId);

  useEffect(() => {
    if (!classId || knownClass || sessionId || loadingSessions) return;
    const controller = new AbortController();
    apiRequest<{ id: string; name: string }>(token, `/teacher/classes/${encodeURIComponent(classId)}`, { signal: controller.signal })
      .then((item) => { if (!controller.signal.aborted) setLookup({ ...item, error: "" }); })
      .catch((cause: unknown) => { if (!controller.signal.aborted) setLookup({ id: classId, name: "", error: errorMessage(cause) }); });
    return () => controller.abort();
  }, [token, classId, knownClass, sessionId, loadingSessions, lookupRevision]);

  const registerGuard = useCallback((next: AttendanceLeaveGuard | null) => {
    guard.current = next;
    onLeaveGuardChange(next);
  }, [onLeaveGuardChange]);
  const loaded = useCallback((item: ManagedSession) => {
    setSnapshot(item); setClassId(item.class_id); setSessionId(item.id);
    onSelectionChange(item.class_id, item.id);
  }, [onSelectionChange]);
  function change(proceed: () => void) { if (guard.current) guard.current(proceed); else proceed(); }

  return <section className="space-y-5 text-pororo-ink">
    <div><h2 className="text-2xl font-extrabold sm:text-[28px]">Điểm danh</h2><p className="mt-1 text-sm text-pororo-ink/75">Lưu điểm danh từng học viên hoặc hàng loạt, sau đó xác nhận buổi học đã giảng dạy.</p></div>
    <div className="grid gap-3 rounded-2xl border border-pororo-border bg-pororo-card p-4 sm:grid-cols-2 sm:p-5">
      <FormField id="attendance-class" label="Lớp học"><Select id="attendance-class" value={selectedClass} disabled={working || (loadingSessions && !snapshot)} onChange={(event) => {
        const id = event.target.value;
        change(() => { setClassId(id); setSessionId(""); setSnapshot(null); });
      }}><option value="" disabled>Chọn lớp</option>
        {selectedClass && !classOptions.has(selectedClass) && <option value={selectedClass}>Lớp đang được xác minh</option>}
        {Array.from(classOptions, ([id, name]) => <option key={id} value={id}>{name}</option>)}
      </Select></FormField>
      <FormField id="attendance-session" label="Buổi giảng dạy"><Select id="attendance-session" value={currentId} disabled={working || !selectedClass || (loadingSessions && !snapshot)} onChange={(event) => {
        const id = event.target.value;
        change(() => { setClassId(selectedClass); setSessionId(id); setSnapshot(null); });
      }}><option value="" disabled>Chọn buổi giảng dạy</option>
        {currentId && !classSessions.some((item) => item.id === currentId) && <option value={currentId}>Buổi đang được xác minh</option>}
        {classSessions.map((item) => <option key={item.id} value={item.id}>{formatDate(item.session_date)} · {shiftLabels[item.shift_code]} · {item.makeup_for_session_id ? "Học bù" : "Chính khóa"}{item.status === "cancelled" ? " · Đã hủy" : item.confirmed_at ? " · Đã xác nhận" : ""}</option>)}
      </Select></FormField>
    </div>
    {sessionsError && <div role="alert" className="space-y-2 rounded-lg bg-red-50 p-3 text-sm text-red-800"><p>Không tải được bộ chọn lịch dạy: {sessionsError}</p><Button variant="secondary" disabled={working || loadingSessions} onClick={onReloadSessions}>Tải lại lịch dạy</Button></div>}
    {currentId ? <AttendanceEditor key={currentId} token={token} sessionId={currentId} expectedClassId={classId || (!sessionId ? selectedClass : "")} onLoaded={loaded} onConfirmed={onConfirmed} onLeaveGuardChange={registerGuard} onWorkingChange={setWorking} />
      : loadingSessions ? <p role="status">Đang tải lịch dạy…</p>
        : classId && !knownClass && lookup?.id !== classId ? <p role="status">Đang xác minh lớp được chọn…</p>
          : lookup?.id === classId && lookup.error ? <div role="alert" className="text-sm text-red-800"><p>{lookup.error}</p><Button variant="secondary" className="mt-2" onClick={() => setLookupRevision((value) => value + 1)}>Thử lại</Button></div>
            : <p className="text-sm text-pororo-ink/75">Chưa có buổi giảng dạy thuộc phạm vi được chọn.</p>}
  </section>;
}
