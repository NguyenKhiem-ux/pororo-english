"use client";

import { useEffect, useId, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Modal } from "@/components/ui/modal";
import { focusRing } from "@/components/ui/styles";
import { ClassFormModal, type CourseOption, type EnglishClass } from "@/features/admin/class-ui";
import { patternLabels, shiftLabels, type StudyPattern, type ShiftCode } from "@/features/scheduling/schedule-utils";
import { ApiError, apiRequest, loadApiOptions } from "@/lib/api/admin-api";
import { registrationError } from "./registration-request-dialog";
import type { RegistrationRequest } from "./registration-types";

type ClassOption = { id: string; name: string; study_pattern: StudyPattern; shift_code: ShiftCode; max_students: number; active_enrollments: number; remaining_slots: number };

export function DemandAssignmentDialog({ token, requests, reservationId, onClose, onAssigned, onReload, onClassCreated }: {
  token: string; requests: RegistrationRequest[]; onClose: () => void; onAssigned: (count: number) => void;
  onReload: () => void; onClassCreated: () => void;
  reservationId?: string;
}) {
  const group = requests[0];
  const [selected, setSelected] = useState(requests.map((r) => r.id));
  const [classId, setClassId] = useState("");
  const [revision, setRevision] = useState(0);
  const [settled, setSettled] = useState<{ key: string; classes: ClassOption[]; courses: CourseOption[]; error: string } | null>(null);
  const [creating, setCreating] = useState(false);
  const [created, setCreated] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const saving = useRef(false);
  const selectId = useId();
  const key = `${token}|${group.course_id}|${group.study_pattern}|${group.shift_code}|${revision}`;
  const current = settled?.key === key ? settled : null;
  const target = current?.classes.find((item) => item.id === classId);
  const tooMany = !!target && selected.length > target.remaining_slots;
  useEffect(() => {
    const controller = new AbortController();
    const params = new URLSearchParams({ course_id: group.course_id!, study_pattern: group.study_pattern!, shift_code: group.shift_code! });
    Promise.all([
      loadApiOptions<ClassOption>(token, `/staff/registration-classes?${params}`, controller.signal),
      loadApiOptions<CourseOption>(token, "/staff/classes/course-options", controller.signal),
    ]).then(([classes, courses]) => {
      if (!controller.signal.aborted) setSettled({ key, classes, courses, error: "" });
    }).catch((failure) => {
      if (!controller.signal.aborted) setSettled({ key, classes: [], courses: [], error: registrationError(failure) });
    });
    return () => controller.abort();
  }, [token, group.course_id, group.study_pattern, group.shift_code, key]);

  async function assign() {
    if (saving.current || !target || !selected.length || tooMany) return;
    saving.current = true; setBusy(true); setError("");
    try {
      const result = await apiRequest<{ total: number }>(token, "/staff/registration-requests/assign", {
        method: "POST", body: JSON.stringify({ class_id: target.id, request_ids: selected, ...(reservationId ? { reservation_id: reservationId } : {}) }),
      });
      onAssigned(result.total);
    } catch (failure) {
      const uncertain = failure instanceof TypeError || (failure instanceof ApiError && (failure.status === 0 || failure.status >= 500));
      setError(registrationError(failure) + (uncertain ? " Chưa xác định được kết quả; hãy kiểm tra danh sách ghi danh trước khi gửi lại." : ""));
      setRevision((value) => value + 1); onReload();
    } finally { saving.current = false; setBusy(false); }
  }

  if (creating) return <ClassFormModal courses={current?.courses ?? []}
    prefill={{ course_id: group.course_id!, study_pattern: group.study_pattern!, shift_code: group.shift_code! }}
    onClose={() => setCreating(false)} onSubmit={async (data) => {
      const item = await apiRequest<EnglishClass>(token, "/staff/classes", { method: "POST", body: JSON.stringify(data) });
      setCreated(item.name); setClassId(item.id); setRevision((value) => value + 1); setCreating(false); onClassCreated();
    }} />;

  return <Modal title="Xếp lớp" busy={busy}
    onClose={() => { if (!saving.current) onClose(); }} footer={<>
      <Button variant="secondary" disabled={busy} onClick={onClose}>Hủy</Button>
      <Button disabled={busy || !target || !selected.length || tooMany} onClick={assign}>{busy ? "Đang ghi danh…" : `Xếp lớp (${selected.length})`}</Button>
    </>}>
    <div className="space-y-4 text-sm">
      <div><h3 className="wrap-anywhere text-lg font-bold">{group.requested_course_name}</h3>
        <p className="mt-1">{patternLabels[group.study_pattern!]} · {shiftLabels[group.shift_code!]}</p></div>
      <details className="border-b border-pororo-border pb-3">
        <summary className={`cursor-pointer font-semibold ${focusRing}`}>Đã chọn {selected.length}/{requests.length} học viên · Điều chỉnh lựa chọn</summary>
      <fieldset disabled={busy} className="mt-3 space-y-2">
        <legend className="sr-only">Học viên được xếp lớp</legend>
        <div className="max-h-44 space-y-2 overflow-y-auto rounded-lg border border-pororo-border p-3">
          {requests.map((r) => <label key={r.id} className="flex items-start gap-3">
            <input type="checkbox" className={`mt-1 size-4 shrink-0 accent-pororo-active ${focusRing}`} checked={selected.includes(r.id)}
              onChange={(event) => setSelected((ids) => event.target.checked ? [...ids, r.id] : ids.filter((id) => id !== r.id))} />
            <span className="min-w-0 wrap-anywhere"><span className="font-semibold">{r.student_name}</span><span className="block text-xs text-pororo-ink/75">{r.student_email}</span></span>
          </label>)}
        </div>
      </fieldset></details>
      {!current ? <p role="status">Đang tải lớp phù hợp…</p> : current.error ? <div role="alert" className="space-y-2 rounded-lg bg-red-50 p-3 text-red-800">
        <p>{current.error}</p><Button variant="secondary" onClick={() => setRevision((value) => value + 1)}>Thử lại</Button>
      </div> : <>
        {created && <p role="status" className="rounded-lg bg-green-50 p-3 text-green-800">Đã tạo lớp {created} với 0 học viên. Chọn lớp và xác nhận xếp lớp để ghi danh.</p>}
        <div className="grid grid-cols-2 border-b border-pororo-border">
          <span className="border-b-2 border-pororo-active bg-pororo-content px-3 py-3 text-center font-bold text-pororo-active">Chọn lớp có sẵn</span>
          <Button variant="secondary" className="rounded-none border-0" disabled={busy || !current.courses.some((c) => c.id === group.course_id)} onClick={() => setCreating(true)}>Tạo lớp mới</Button>
        </div>
        <fieldset disabled={busy} className="space-y-2">
          <legend className="sr-only">Chọn lớp phù hợp còn đủ chỗ</legend>
          <div className="max-h-72 divide-y divide-pororo-border overflow-y-auto rounded-lg border border-pororo-border">
            {current.classes.map((item) => {
              const insufficient = item.remaining_slots < selected.length;
              return <label key={item.id} className={`flex items-start gap-3 p-3 ${classId === item.id ? "bg-pororo-content" : ""} ${insufficient ? "opacity-60" : "cursor-pointer hover:bg-pororo-hover/40"}`}>
                <input type="radio" name={selectId} value={item.id} checked={classId === item.id} disabled={insufficient || !selected.length} className={`mt-1 size-4 shrink-0 accent-pororo-active ${focusRing}`} onChange={() => { setClassId(item.id); setError(""); }} />
                <span className="flex min-w-0 flex-1 flex-wrap justify-between gap-x-4 gap-y-1">
                  <span className="min-w-0"><span className="block wrap-anywhere font-bold">{item.name}</span><span className="text-xs text-pororo-ink/75">{patternLabels[item.study_pattern]} · {shiftLabels[item.shift_code]}</span></span>
                  <span className="text-right tabular-nums"><span className="block font-semibold">{item.active_enrollments} / {item.max_students}</span><span className={`text-xs ${insufficient ? "text-amber-800" : "text-pororo-ink/75"}`}>Còn {item.remaining_slots} chỗ{insufficient ? " · Không đủ chỗ" : ""}</span></span>
                </span>
              </label>;
            })}
          </div>
        </fieldset>
        {target && <p className="text-sm tabular-nums">Sĩ số sau xếp lớp: <strong>{target.active_enrollments + selected.length} / {target.max_students}</strong></p>}
        {tooMany && <p role="alert" className="rounded-lg bg-amber-50 p-3 text-amber-800">Không đủ chỗ cho {selected.length} học viên. Bỏ chọn bớt học viên, chọn lớp khác hoặc tạo lớp mới.</p>}
        {!current.classes.length && <p>Chưa có lớp phù hợp còn chỗ. Bạn có thể tạo lớp mới từ nhu cầu này.</p>}
        <Button variant="secondary" disabled={busy} onClick={() => { setError(""); setRevision((value) => value + 1); }}>Tải lại lớp</Button>
        {!current.courses.some((c) => c.id === group.course_id) && <p className="text-amber-800">Khóa học đã ngừng hoạt động hoặc bị xóa, không thể tạo lớp hoặc ghi danh.</p>}
      </>}
      <p className="text-pororo-ink/75">Lớp phải đúng khóa học, lịch và ca mong muốn. Có thể ghi danh khi chưa đủ sĩ số tối thiểu, chưa phân công giáo viên hoặc phòng; thao tác này không khai giảng lớp.</p>
      {error && <div role="alert" className="rounded-lg bg-red-50 p-3 text-red-800"><p>{error}</p><p className="mt-1">Không ghi danh dở dang. Kiểm tra lại lựa chọn hoặc đóng để điều chỉnh danh sách.</p></div>}
    </div>
  </Modal>;
}
