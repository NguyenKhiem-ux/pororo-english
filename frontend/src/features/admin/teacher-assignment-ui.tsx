"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { adminRequest, ApiError, loadAdminOptions } from "@/lib/api/admin-api";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/form-controls";
import { FormField } from "@/components/ui/form-field";
import { ConfirmDialog, Modal } from "@/components/ui/modal";
import { Pagination } from "@/components/ui/pagination";

type Teacher = { id: string; full_name: string; email: string };
export type Assignment = {
  id: string; teacher_id: string; class_id: string; teacher_name: string; teacher_email: string;
  class_name: string; study_pattern: string; shift_code: string; status: "active" | "cancelled";
  created_at: string; cancelled_at: string | null;
};
export type ClassInfo = {
  id: string; name: string; course_id: string; course_name: string;
  study_pattern: string; shift_code: string; status: "pending" | "ongoing" | "completed" | "cancelled";
  start_date: string | null; end_date: string | null;
};
export type AssignmentClass = ClassInfo & { assignment: Assignment | null; has_scheduled_sessions: boolean };
export const patternLabels: Record<string, string> = { "246": "Thứ 2, 4, 6", "357": "Thứ 3, 5, 7" };
export const shiftLabels: Record<string, string> = { evening_1: "18:00–19:45", evening_2: "20:00–21:45" };
export const classStatusLabels = { pending: "Chờ mở", ongoing: "Đang học", completed: "Đã kết thúc", cancelled: "Đã hủy" };

export function assignmentError(error: unknown): string {
  if (error instanceof ApiError && error.status === 503) return "Hệ thống tạm thời chưa thể xử lý. Vui lòng giữ lựa chọn và thử lại sau.";
  if (error instanceof TypeError) return "Không kết nối được với máy chủ. Vui lòng kiểm tra kết nối và thử lại.";
  const message = error instanceof Error ? error.message : "Không thể xử lý phân công giáo viên. Vui lòng thử lại.";
  const translations: Record<string, string> = {
    "Hay huy cac buoi hoc da len lich truoc khi doi giao vien": "Hãy hủy các buổi học đã lên lịch trước khi đổi giáo viên.",
    "Hay huy cac buoi hoc da len lich truoc khi huy phan cong": "Hãy hủy các buổi học đã lên lịch trước khi hủy phân công.",
  };
  return translations[message] ?? message;
}

function dateLabel(value: string | null) { return value ? value.split("-").reverse().join("/") : "Chưa có"; }
export function timeLabel(value: string | null) {
  return value ? new Date(value).toLocaleString("vi-VN", { timeZone: "Asia/Ho_Chi_Minh" }) : "—";
}

export function ClassInformation({ item }: { item: ClassInfo }) {
  return <dl className="grid gap-x-5 gap-y-3 rounded-lg bg-pororo-content p-4 text-sm sm:grid-cols-2">
    {[
      ["Lớp học", item.name], ["Khóa học", item.course_name],
      ["Lịch học", patternLabels[item.study_pattern] ?? "Chưa có"], ["Ca học", shiftLabels[item.shift_code] ?? "Chưa có"],
      ["Thời gian lớp", `${dateLabel(item.start_date)} – ${dateLabel(item.end_date)}`], ["Trạng thái lớp", classStatusLabels[item.status]],
    ].map(([label, value]) => <div key={label} className="min-w-0"><dt className="text-xs text-pororo-ink/75">{label}</dt><dd className="mt-1 break-words font-semibold">{value}</dd></div>)}
  </dl>;
}

export function AssignmentForm({ token, row, onClose, onSaved }: {
  token: string; row?: AssignmentClass; onClose: () => void; onSaved: (changed: boolean) => void;
}) {
  const currentAssignment = row?.assignment;
  const changing = Boolean(currentAssignment);
  const [classes, setClasses] = useState<ClassInfo[]>([]);
  const [teachers, setTeachers] = useState<Teacher[]>([]);
  const [classId, setClassId] = useState(row?.id ?? "");
  const [teacherId, setTeacherId] = useState("");
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const [discard, setDiscard] = useState(false);
  const [revision, setRevision] = useState(0);
  const submitting = useRef(false);
  const errorRef = useRef<HTMLParagraphElement>(null);
  const selectedClass = classes.find((item) => item.id === classId);

  useEffect(() => {
    const controller = new AbortController();
    Promise.all([
      changing && row ? Promise.resolve([row]) : loadAdminOptions<ClassInfo>(token, "/teacher-assignments/classes?assignment_status=unassigned", controller.signal),
      loadAdminOptions<Teacher>(token, "/teacher-assignments/teachers", controller.signal),
    ]).then(([classOptions, teacherOptions]) => {
      if (controller.signal.aborted) return;
      setClasses(classOptions); setTeachers(teacherOptions); setLoadError("");
    }).catch((failure) => { if (!controller.signal.aborted) setLoadError(assignmentError(failure)); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [token, changing, row, revision]);
  useEffect(() => { if (error) errorRef.current?.focus(); }, [error]);

  function requestClose() {
    if (submitting.current) return;
    if (teacherId || classId !== (row?.id ?? "")) setDiscard(true);
    else onClose();
  }
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting.current || loading || loadError || !selectedClass || !teachers.some((item) => item.id === teacherId) || teacherId === currentAssignment?.teacher_id || (changing && row?.has_scheduled_sessions)) return;
    submitting.current = true; setSaving(true); setError("");
    try {
      await adminRequest<Assignment>(token, currentAssignment ? `/teacher-assignments/${currentAssignment.id}` : "/teacher-assignments", {
        method: changing ? "PUT" : "POST",
        body: JSON.stringify(changing ? { teacher_id: teacherId } : { class_id: classId, teacher_id: teacherId }),
      });
      onSaved(changing);
    } catch (failure) { setError(assignmentError(failure)); }
    finally { submitting.current = false; setSaving(false); }
  }

  return <>
    <Modal title={changing ? "Đổi giáo viên" : "Phân công giáo viên"} busy={saving} onClose={requestClose} footer={<>
      <Button variant="secondary" disabled={saving} onClick={requestClose}>Đóng</Button>
      <Button type="submit" form="teacher-assignment-form" disabled={saving || loading || Boolean(loadError) || !selectedClass || !teachers.length || Boolean(changing && row?.has_scheduled_sessions)}>
        {saving ? "Đang lưu…" : changing ? "Xác nhận thay đổi" : "Xác nhận phân công"}
      </Button>
    </>}>
      <form id="teacher-assignment-form" onSubmit={submit} className="space-y-4">
        {loading && <p role="status" className="text-sm">Đang tải lớp và giáo viên…</p>}
        {loadError && <div role="alert" className="space-y-2 text-sm text-red-800"><p>{loadError}</p><Button variant="secondary" onClick={() => { setLoading(true); setRevision((value) => value + 1); }}>Thử tải lại</Button></div>}
        <fieldset disabled={loading || saving || Boolean(loadError)} className="space-y-4">
          <FormField id="assignment-class" label="Lớp học" required>
            <Select id="assignment-class" name="class_id" required disabled={changing} value={classId} onChange={(event) => { setClassId(event.target.value); setError(""); }}>
              <option value="">Chọn lớp chưa có giáo viên</option>
              {classId && !selectedClass && <option value={classId} disabled>Lớp không còn khả dụng — hãy chọn lại</option>}
              {classes.map((item) => <option key={item.id} value={item.id}>{item.name} · {classStatusLabels[item.status]}</option>)}
            </Select>
          </FormField>
          {!loading && !loadError && !classes.length && <p className="text-sm text-pororo-ink/75">Không có lớp Chờ mở hoặc Đang học chưa được phân công.</p>}
          {selectedClass && <ClassInformation item={selectedClass} />}
          {row?.assignment && <p className="text-sm">Giáo viên hiện tại: <strong>{row.assignment.teacher_name}</strong><span className="mt-1 block break-all text-xs text-pororo-ink/75">{row.assignment.teacher_email}</span></p>}
          <FormField id="assignment-teacher" label={changing ? "Giáo viên mới" : "Giáo viên"} required>
            <Select id="assignment-teacher" name="teacher_id" required value={teacherId} onChange={(event) => { setTeacherId(event.target.value); setError(""); }}>
              <option value="">Chọn giáo viên đang hoạt động</option>
              {teachers.filter((item) => item.id !== row?.assignment?.teacher_id).map((item) => <option key={item.id} value={item.id}>{item.full_name} · {item.email}</option>)}
            </Select>
          </FormField>
          {!loading && !loadError && !teachers.filter((item) => item.id !== row?.assignment?.teacher_id).length && <p className="text-sm text-pororo-ink/75">Không có giáo viên đang hoạt động phù hợp để lựa chọn.</p>}
        </fieldset>
        <p className="text-xs text-pororo-ink/75">Mỗi lớp có một giáo viên đang hiệu lực. Hệ thống kiểm tra xung đột lịch khi xác nhận.</p>
        {changing && row?.has_scheduled_sessions && <p className="text-sm text-amber-800">Chưa thể đổi giáo viên vì phân công còn buổi học đã lên lịch.</p>}
        {error && <p ref={errorRef} tabIndex={-1} role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-800">{error}</p>}
      </form>
    </Modal>
    {discard && <ConfirmDialog title="Bỏ thay đổi chưa lưu?" size="compact" confirmLabel="Bỏ thay đổi" cancelLabel="Tiếp tục chỉnh sửa" onClose={() => setDiscard(false)} onConfirm={onClose}>
      <p className="text-sm">Lựa chọn phân công chưa được lưu.</p>
    </ConfirmDialog>}
  </>;
}

export function AssignmentHistory({ token, initialClassId, onClose }: { token: string; initialClassId: string; onClose: () => void }) {
  const [classes, setClasses] = useState<ClassInfo[]>([]);
  const [classId, setClassId] = useState(initialClassId);
  const [query, setQuery] = useState({ offset: 0, limit: 10 });
  const [data, setData] = useState<{ items: Assignment[]; total: number }>({ items: [], total: 0 });
  const [loading, setLoading] = useState(Boolean(initialClassId));
  const [optionsLoading, setOptionsLoading] = useState(true);
  const [optionsError, setOptionsError] = useState("");
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    loadAdminOptions<ClassInfo>(token, "/classes", controller.signal).then((items) => {
      if (!controller.signal.aborted) { setClasses(items); setOptionsError(""); }
    }).catch((failure) => { if (!controller.signal.aborted) setOptionsError(assignmentError(failure)); })
      .finally(() => { if (!controller.signal.aborted) setOptionsLoading(false); });
    return () => controller.abort();
  }, [token, revision]);
  useEffect(() => {
    if (!classId) return;
    const controller = new AbortController();
    const params = new URLSearchParams({ class_id: classId, limit: String(query.limit), offset: String(query.offset) });
    adminRequest<{ items: Assignment[]; total: number }>(token, `/teacher-assignments?${params}`, { signal: controller.signal }).then((result) => {
      if (!controller.signal.aborted) { setData(result); setError(""); }
    }).catch((failure) => { if (!controller.signal.aborted) { setData({ items: [], total: 0 }); setError(assignmentError(failure)); } })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [token, classId, query, revision]);

  return <Modal title="Lịch sử phân công giáo viên" onClose={onClose} footer={<Button variant="secondary" onClick={onClose}>Đóng</Button>}>
    <div className="space-y-4 text-sm">
      <FormField id="assignment-history-class" label="Lớp học">
        <Select id="assignment-history-class" name="history_class_id" disabled={optionsLoading} value={classId} onChange={(event) => {
          setClassId(event.target.value); setQuery((current) => ({ ...current, offset: 0 })); setLoading(Boolean(event.target.value)); setError("");
        }}>
          <option value="">Chọn lớp để xem lịch sử</option>
          {classId && !classes.some((item) => item.id === classId) && <option value={classId}>{data.items[0]?.class_name ?? "Lớp đã chọn"}</option>}
          {classes.map((item) => <option key={item.id} value={item.id}>{item.name} · {classStatusLabels[item.status]}</option>)}
        </Select>
      </FormField>
      <p className="text-xs text-pororo-ink/75">Bao gồm cả lớp đã kết thúc. Lịch sử hiển thị thời điểm tạo và hủy/kết thúc được hệ thống lưu.</p>
      {(optionsLoading || loading) && <p role="status">Đang tải lịch sử…</p>}
      {(optionsError || error) && <div role="alert" className="space-y-2 text-red-800"><p>{optionsError || error}</p><Button variant="secondary" onClick={() => { setOptionsLoading(true); setLoading(Boolean(classId)); setRevision((value) => value + 1); }}>Thử tải lại</Button></div>}
      {classId && !loading && !error && <>
        <ol className="divide-y divide-pororo-border">
          {data.items.map((item) => <li key={item.id} className="space-y-2 py-3 first:pt-0">
            <div className="flex flex-wrap items-center justify-between gap-2"><strong>{item.teacher_name}</strong><span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${item.status === "active" ? "bg-green-100 text-green-800" : "bg-slate-100 text-slate-600"}`}>{item.status === "active" ? "Đang hiệu lực" : "Đã hủy / Kết thúc"}</span></div>
            <p className="break-all text-xs text-pororo-ink/75">{item.teacher_email}</p>
            <dl className="grid gap-2 text-xs sm:grid-cols-2"><div><dt className="text-pororo-ink/75">Bắt đầu phân công</dt><dd className="mt-1">{timeLabel(item.created_at)}</dd></div><div><dt className="text-pororo-ink/75">Kết thúc / Hủy</dt><dd className="mt-1">{timeLabel(item.cancelled_at)}</dd></div></dl>
            <p className="text-xs text-pororo-ink/75">{patternLabels[item.study_pattern] ?? "—"} · {shiftLabels[item.shift_code] ?? "—"}</p>
          </li>)}
        </ol>
        {!data.items.length && <p>Lớp này chưa có lịch sử phân công.</p>}
        <Pagination page={Math.floor(query.offset / query.limit) + 1} pageSize={query.limit} total={data.total} itemCount={data.items.length} loading={loading} disabled={loading} ariaLabel="Phân trang lịch sử phân công"
          onPageChange={(page) => { setLoading(true); setQuery((current) => ({ ...current, offset: (page - 1) * current.limit })); }}
          onPageSizeChange={(limit) => { setLoading(true); setQuery({ limit, offset: 0 }); }} />
      </>}
      {!classId && !optionsLoading && !optionsError && <p className="text-pororo-ink/75">Chọn một lớp để tra cứu các lần phân công.</p>}
    </div>
  </Modal>;
}
