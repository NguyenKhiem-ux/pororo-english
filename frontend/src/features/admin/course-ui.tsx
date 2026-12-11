"use client";

import { useEffect, useId, useRef, useState, type FormEvent } from "react";
import { ActionMenu } from "@/components/ui/action-menu";
import { Button } from "@/components/ui/button";
import { Input, Select, Textarea } from "@/components/ui/form-controls";
import { FormField } from "@/components/ui/form-field";
import { Modal, ConfirmDialog } from "@/components/ui/modal";
import type { DataTableColumn } from "@/components/ui/data-table";
import { adminRequest, ApiError } from "@/lib/api/admin-api";
const normalizeCode = (value: string) => value.replace(/\s/g, "").toUpperCase();

export type Course = {
  id: string; name: string; program: string; duration_months: number;
  code: string | null; default_min_students: number | null; default_max_students: number | null;
  standard_tuition: string; total_sessions: number | null; passing_score: string | null;
  status: "active" | "inactive"; description: string | null;
  created_at?: string; updated_at?: string;
};
export type CourseInput = {
  name: string; program: string; duration_months: number; standard_tuition: string;
  total_sessions: number; passing_score: string; status: Course["status"]; description: string | null;
  code?: string; default_min_students?: number; default_max_students?: number; deactivation_reason?: string;
};
export const errorMessage = (error: unknown) => error instanceof Error ? error.message : "Không thể kết nối Backend";

const formatMoney = (value: string) => `${Number(value).toLocaleString("vi-VN", { maximumFractionDigits: 2 })} ₫`;
export const score = (value: string | null) => value === null ? "—" : Number(value).toLocaleString("vi-VN", { minimumFractionDigits: 1, maximumFractionDigits: 2 });


export const courseColumns: DataTableColumn[] = [
  { key: "index", label: "STT", className: "w-16 text-center" },
  { key: "name", label: "Tên khóa học", className: "min-w-60" },
  { key: "sessions", label: "Số buổi", className: "w-24 text-center" },
  { key: "score", label: "Điểm đạt", className: "w-24 text-center" },
  { key: "status", label: "Trạng thái", className: "w-48" },
  { key: "actions", label: "Thao tác", className: "w-24 text-center" },
];

type CourseForm = {
  name: string; program: string; duration_months: string; total_sessions: string;
  standard_tuition: string; passing_score: string; status: Course["status"]; description: string;
  code: string; default_min_students: string; default_max_students: string;
};
type FormErrors = Partial<Record<keyof CourseForm, string>>;
export type ModalState = { kind: "form"; course?: Course } | { kind: "details" | "delete"; course: Course };

function formFor(course?: Course): CourseForm {
  return {
    name: course?.name ?? "", program: course?.program ?? "", duration_months: course ? String(course.duration_months) : "",
    total_sessions: course?.total_sessions == null ? "" : String(course.total_sessions),
    standard_tuition: course?.standard_tuition ?? "", passing_score: course?.passing_score ?? "",
    status: course?.status ?? "active", description: course?.description ?? "",
    code: course?.code ?? "", default_min_students: course?.default_min_students == null ? "" : String(course.default_min_students),
    default_max_students: course?.default_max_students == null ? "" : String(course.default_max_students),
  };
}

function validate(form: CourseForm, configuring: boolean): FormErrors {
  const errors: FormErrors = {};
  if (!form.name.trim()) errors.name = "Vui lòng nhập tên khóa học.";
  else if (form.name.trim().length > 150) errors.name = "Tên khóa học tối đa 150 ký tự.";
  if (!form.program.trim()) errors.program = "Vui lòng nhập chương trình.";
  else if (form.program.trim().length > 100) errors.program = "Chương trình tối đa 100 ký tự.";
  if (!/^\d+$/.test(form.duration_months) || Number(form.duration_months) < 1 || Number(form.duration_months) > 120)
    errors.duration_months = "Nhập số nguyên từ 1 đến 120 tháng.";
  if (!/^\d+$/.test(form.total_sessions) || Number(form.total_sessions) < 1 || Number(form.total_sessions) > 2147483647)
    errors.total_sessions = "Nhập số buổi nguyên dương, tối đa 2.147.483.647.";
  if (!/^\d+(?:\.\d{1,2})?$/.test(form.standard_tuition) || Number(form.standard_tuition) > 999999999999.99)
    errors.standard_tuition = "Học phí từ 0 đến 999.999.999.999,99 VND, tối đa 2 chữ số thập phân.";
  if (!/^\d+(?:\.\d{1,2})?$/.test(form.passing_score) || Number(form.passing_score) > 10)
    errors.passing_score = "Nhập điểm từ 0 đến 10, tối đa 2 chữ số thập phân.";
  if (Array.from(form.description).length > 1000) errors.description = "Mô tả khóa học tối đa 1.000 ký tự.";
  else if (form.description.includes("\0")) errors.description = "Mô tả không được chứa ký tự null.";
  if (configuring) {
    if (!/^[A-Z0-9_-]{1,50}$/.test(normalizeCode(form.code)))
      errors.code = "Nhập mã từ 1–50 ký tự gồm A–Z, số, dấu gạch ngang hoặc gạch dưới.";
    for (const key of ["default_min_students", "default_max_students"] as const) {
      if (!/^\d+$/.test(form[key]) || Number(form[key]) < 1 || Number(form[key]) > 2147483647)
        errors[key] = "Nhập sĩ số nguyên dương, tối đa 2.147.483.647.";
    }
    if (!errors.default_min_students && !errors.default_max_students && Number(form.default_min_students) > Number(form.default_max_students))
      errors.default_max_students = "Sĩ số tối đa phải lớn hơn hoặc bằng sĩ số tối thiểu.";
  }
  return errors;
}

function useDeactivationImpact(token: string, courseId?: string) {
  const [result, setResult] = useState<{ count?: number; error?: string }>({});
  useEffect(() => {
    if (!courseId) return;
    const controller = new AbortController();
    adminRequest<{ waiting_requests: number }>(token, `/courses/${courseId}/deactivation-check`, { signal: controller.signal })
      .then((data) => { if (!controller.signal.aborted) setResult({ count: data.waiting_requests }); })
      .catch((error) => { if (!controller.signal.aborted) setResult({ error: errorMessage(error) }); });
    return () => controller.abort();
  }, [token, courseId]);
  return result;
}

function DeactivationImpact({ impact }: { impact: { count?: number; error?: string } }) {
  return <div className="space-y-2 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
    {impact.error ? <p role="alert">{impact.error} Đóng và mở lại để kiểm tra.</p> : impact.count === undefined ? <p role="status">Đang kiểm tra nhu cầu chờ xếp lớp…</p> :
      <p><strong>{impact.count} yêu cầu đang chờ</strong> sẽ bị hủy; học viên có thể đăng ký khóa khác. Số lượng được kiểm tra lại khi lưu.</p>}
    <p>Các lớp hiện có được giữ nguyên, không tự động hủy. Kích hoạt lại khóa học không khôi phục yêu cầu đã hủy.</p>
  </div>;
}

export function CourseFormModal({ token, course, onClose, onSubmit }: {
  token: string; course?: Course; onClose: () => void; onSubmit: (data: CourseInput) => Promise<void>;
}) {
  const [initial] = useState(() => formFor(course));
  const [form, setForm] = useState(initial);
  const [errors, setErrors] = useState<FormErrors>({});
  const [serverError, setServerError] = useState("");
  const [busy, setBusy] = useState(false);
  const saving = useRef(false);
  const formRef = useRef<HTMLFormElement>(null);
  const [discard, setDiscard] = useState(false);
  const formId = useId();
  const dirty = JSON.stringify(form) !== JSON.stringify(initial);
  const legacy = course && course.code == null && course.default_min_students == null && course.default_max_students == null;
  const configuring = !legacy || Boolean(form.code.trim() || form.default_min_students || form.default_max_students);
  const deactivating = course?.status === "active" && form.status === "inactive";
  const impact = useDeactivationImpact(token, course?.id);
  const [reason, setReason] = useState("");
  const [confirmed, setConfirmed] = useState(false);

  function change<K extends keyof CourseForm>(field: K, value: CourseForm[K]) {
    setForm((current) => ({ ...current, [field]: value }));
    setErrors((current) => ({ ...current, [field]: undefined }));
    setServerError("");
  }
  function requestClose() {
    if (saving.current) return;
    if (dirty) setDiscard(true);
    else onClose();
  }
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (saving.current) return;
    if (deactivating && (!reason.trim() || !confirmed || impact.count === undefined)) {
      setServerError("Vui lòng kiểm tra ảnh hưởng, nhập lý do và xác nhận ngừng hoạt động.");
      return;
    }
    const nextErrors = validate(form, configuring);
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length) {
      window.requestAnimationFrame(() => formRef.current?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus());
      return;
    }
    saving.current = true;
    setBusy(true);
    setServerError("");
    try {
      await onSubmit({
        name: form.name.trim(), program: form.program.trim(),
        duration_months: Number(form.duration_months), total_sessions: Number(form.total_sessions),
        standard_tuition: form.standard_tuition, passing_score: form.passing_score,
        status: form.status, description: form.description.trim() ? form.description : null,
        ...(deactivating ? { deactivation_reason: reason.trim() } : {}),
        ...(configuring ? {
          code: normalizeCode(form.code), default_min_students: Number(form.default_min_students),
          default_max_students: Number(form.default_max_students),
        } : {}),
      });
    } catch (error) {
      const fieldErrors: FormErrors = {};
      if (error instanceof ApiError && Array.isArray(error.detail)) {
        for (const issue of error.detail as { loc?: (string | number)[]; msg?: string }[]) {
          const field = issue.loc?.[1];
          if (typeof field === "string" && Object.hasOwn(form, field) && issue.msg) {
            fieldErrors[field as keyof CourseForm] = "Giá trị không hợp lệ. Vui lòng kiểm tra lại.";
          }
        }
      }
      setErrors(fieldErrors);
      setServerError(error instanceof ApiError && error.status === 422 && Array.isArray(error.detail)
        ? "Thông tin khóa học chưa hợp lệ. Vui lòng kiểm tra các trường được đánh dấu."
        : errorMessage(error));
      window.requestAnimationFrame(() => formRef.current?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus());
    } finally {
      saving.current = false;
      setBusy(false);
    }
  }
  const descriptionLength = Array.from(form.description).length;

  const numberFields = [
    ["duration_months", "Thời lượng (tháng)", 1, 120, 1],
    ["total_sessions", "Tổng số buổi", 1, 2147483647, 1],
    ["standard_tuition", "Học phí (VND)", 0, 999999999999.99, 0.01],
    ["passing_score", "Điểm chuẩn đầu ra (0–10)", 0, 10, 0.01],
  ] as const;
  return <>
    <Modal title={course ? "Chỉnh sửa khóa học" : "Thêm khóa học"} busy={busy} onClose={requestClose} footer={<>
      <Button type="button" disabled={busy} onClick={requestClose} variant="secondary">Hủy</Button>
      <Button type="submit" form={formId} disabled={busy}>{busy ? "Đang lưu..." : "Lưu"}</Button>
    </>}>
      <form id={formId} ref={formRef} onSubmit={submit} noValidate className="space-y-4">
        <fieldset disabled={busy} className="space-y-4">
          <legend className="mb-4 text-base font-bold">Thông tin khóa học</legend>
          {([['name', 'Tên khóa học', 150], ['program', 'Chương trình', 100]] as const).map(([key, label, maxLength]) => <FormField key={key} id={key} label={label} error={errors[key]} required>
            <Input id={key} name={key} required maxLength={maxLength} value={form[key]} onChange={(event) => change(key, event.target.value)} aria-invalid={Boolean(errors[key])} aria-describedby={errors[key] ? `${key}-error` : undefined} />
          </FormField>)}
          <div className="grid gap-4 sm:grid-cols-2">
            {numberFields.map(([key, label, min, max, step]) => <FormField key={key} id={key} label={label} error={errors[key]} required>
              <Input id={key} name={key} type="number" required min={min} max={max} step={step} value={form[key]} onChange={(event) => change(key, event.target.value)} aria-invalid={Boolean(errors[key])} aria-describedby={errors[key] ? `${key}-error` : undefined} />
            </FormField>)}
          </div>
          <FormField id="status" label="Trạng thái">
            <Select id="status" value={form.status} onChange={(event) => change("status", event.target.value as CourseForm["status"])}>
              <option value="active">Hoạt động</option><option value="inactive">Ngừng hoạt động</option>
            </Select>
          </FormField>
          {deactivating && <div className="space-y-3">
            <DeactivationImpact impact={impact} />
            <FormField id="deactivation-reason" label="Lý do ngừng hoạt động" required>
              <Textarea id="deactivation-reason" required maxLength={500} value={reason} onChange={(event) => setReason(event.target.value)} />
            </FormField>
            <label className="flex items-start gap-2 text-sm"><input type="checkbox" checked={confirmed} onChange={(event) => setConfirmed(event.target.checked)} className="mt-1 accent-pororo-active" />Tôi xác nhận hủy nhu cầu đang chờ của khóa học.</label>
          </div>}
          <FormField id="description" label="Mô tả khóa học (Không bắt buộc)" error={errors.description}>
            <Textarea id="description" rows={4} value={form.description} onChange={(event) => change("description", event.target.value)} aria-invalid={Boolean(errors.description)} aria-describedby={`description-count${errors.description ? " description-error" : ""}`} />
            <p id="description-count" className={`text-right text-xs ${descriptionLength > 1000 ? "text-red-700" : "text-pororo-ink/70"}`}>{descriptionLength}/1000</p>
          </FormField>
        </fieldset>
        <fieldset disabled={busy} className="space-y-4 border-t border-pororo-border pt-5">
          <legend className="mb-4 text-base font-bold">Cấu hình đào tạo</legend>
          {legacy && <p className="text-sm text-pororo-ink/75">Khóa học chưa có cấu hình đào tạo. Có thể giữ trống toàn bộ phần này để chỉ sửa thông tin khóa học.</p>}
          <FormField id="code" label="Mã khóa học" error={errors.code} required={configuring}>
            <Input id="code" name="code" required={configuring} autoComplete="off" autoCapitalize="characters" maxLength={50} value={form.code}
              onChange={(event) => change("code", event.target.value)} onBlur={() => change("code", normalizeCode(form.code))}
              aria-invalid={Boolean(errors.code)} aria-describedby={`code-hint${errors.code ? " code-error" : ""}`} />
            <p id="code-hint" className="text-xs text-pororo-ink/75">Dùng chữ A–Z, số, dấu gạch ngang hoặc gạch dưới. Khoảng trắng được bỏ và chữ được chuyển thành chữ hoa.</p>
          </FormField>
          <div className="grid gap-4 sm:grid-cols-2">
            {([['default_min_students', 'Sĩ số tối thiểu mặc định'], ['default_max_students', 'Sĩ số tối đa mặc định']] as const).map(([key, label]) =>
              <FormField key={key} id={key} label={label} error={errors[key]} required={configuring}>
                <Input id={key} name={key} required={configuring} type="number" min={1} max={2147483647} step={1} value={form[key]}
                  onChange={(event) => change(key, event.target.value)} aria-invalid={Boolean(errors[key])}
                  aria-describedby={errors[key] ? `${key}-error` : undefined} />
              </FormField>)}
          </div>
          <p className="text-xs text-pororo-ink/75">Thay đổi sĩ số mặc định không làm thay đổi sĩ số của các lớp hiện có.</p>
        </fieldset>
        {serverError && <p role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">{serverError}</p>}
        {busy && <p role="status" className="text-sm">Đang lưu khóa học...</p>}
      </form>
    </Modal>
    {discard && <ConfirmDialog title="Bỏ thay đổi chưa lưu?" onClose={() => setDiscard(false)} onConfirm={onClose} cancelLabel="Tiếp tục chỉnh sửa" confirmLabel="Bỏ thay đổi">
      <p className="text-sm leading-relaxed">Những thay đổi trong form chưa được lưu. Bạn có muốn bỏ các thay đổi này?</p>
    </ConfirmDialog>}
  </>;
}

export function DetailModal({ course, onClose }: { course: Course; onClose: () => void }) {
  const fields = [
    ["Mã khóa học", course.code ?? "Chưa cấu hình"], ["Tên khóa học", course.name], ["Chương trình", course.program],
    ["Sĩ số tối thiểu mặc định", course.default_min_students ?? "Chưa cấu hình"],
    ["Sĩ số tối đa mặc định", course.default_max_students ?? "Chưa cấu hình"],
    ["Thời lượng (tháng)", course.duration_months], ["Tổng số buổi", course.total_sessions ?? "Chưa cấu hình"],
    ["Học phí (VND)", formatMoney(course.standard_tuition)], ["Điểm chuẩn đầu ra (0–10)", course.passing_score === null ? "Chưa cấu hình" : score(course.passing_score)],
    ["Trạng thái", course.status === "active" ? "Hoạt động" : "Ngừng hoạt động"],
  ];
  return <Modal title="Chi tiết khóa học" onClose={onClose} footer={<Button type="button" variant="secondary" onClick={onClose}>Đóng</Button>}>
    <dl className="grid gap-x-6 gap-y-5 sm:grid-cols-2">
      {fields.map(([label, value], index) => <div key={label} className={index < 3 ? "sm:col-span-2" : ""}>
        <dt className="mb-1 text-xs font-semibold text-pororo-ink/70">{label}</dt>
        <dd className="break-words text-sm font-semibold">{value}</dd>
      </div>)}
      <div className="border-t border-pororo-border pt-4 sm:col-span-2">
        <dt className="mb-2 text-sm font-semibold">Mô tả khóa học</dt>
        <dd className="whitespace-pre-wrap break-words text-sm leading-relaxed">{course.description || "Chưa có mô tả"}</dd>
      </div>
    </dl>
  </Modal>;
}

export function DeleteModal({ token, course, onClose, onDelete }: {
  token: string; course: Course; onClose: () => void; onDelete: (reason: string) => Promise<void>;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const deleting = useRef(false);
  const [reason, setReason] = useState("");
  const impact = useDeactivationImpact(token, course.id);
  async function remove() {
    if (deleting.current) return;
    if (!reason.trim() || impact.count === undefined) { setError("Vui lòng kiểm tra ảnh hưởng và nhập lý do."); return; }
    deleting.current = true;
    setBusy(true);
    setError("");
    try {
      await onDelete(reason.trim());
    } catch (error) {
      setError(errorMessage(error));
    } finally {
      deleting.current = false;
      setBusy(false);
    }
  }

  return <ConfirmDialog title="Xóa khóa học?" busy={busy} onClose={onClose} onConfirm={remove} confirmLabel={busy ? "Đang xóa..." : "Xóa khóa học"}>
    <p className="text-sm leading-relaxed">Bạn có muốn xóa khóa học <strong>“{course.name}”</strong> khỏi danh sách?</p>
    <p className="mt-3 text-sm leading-relaxed text-pororo-ink/80">Khóa học sẽ được ẩn khỏi danh sách. Dữ liệu lịch sử và lớp học liên quan được giữ nguyên.</p>
    <div className="mt-4 space-y-3"><DeactivationImpact impact={impact} />
      <FormField id="delete-course-reason" label="Lý do" required><Textarea id="delete-course-reason" disabled={busy} required maxLength={500} value={reason} onChange={(event) => setReason(event.target.value)} /></FormField>
    </div>
    {error && <p role="alert" className="mt-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">{error}</p>}
    {busy && <p role="status" className="mt-3 text-sm">Đang xóa khóa học...</p>}
  </ConfirmDialog>;
}

export function RowMenu({ course, anchor, onClose, onSelect }: {
  course: Course; anchor: HTMLButtonElement; onClose: () => void; onSelect: (kind: ModalState["kind"]) => void;
}) {
  return <ActionMenu id="course-row-menu" ariaLabel={`Thao tác ${course.name}`} anchor={anchor} onClose={onClose}
    items={([['details', 'Xem chi tiết'], ['form', 'Chỉnh sửa'], ['delete', 'Xóa khóa học']] as const).map(([kind, label]) => ({
      id: kind, label, danger: kind === "delete", onSelect: () => onSelect(kind),
    }))} />;
}
