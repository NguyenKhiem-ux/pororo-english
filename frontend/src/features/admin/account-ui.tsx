"use client";

import { useEffect, useId, useRef, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { FormField } from "@/components/ui/form-field";
import { Input } from "@/components/ui/form-controls";
import { ConfirmDialog, Modal } from "@/components/ui/modal";
import { Pagination } from "@/components/ui/pagination";
import { adminRequest, ApiError } from "@/lib/api/admin-api";
import { patternLabels, shiftLabels, type StudyPattern, type ShiftCode } from "@/features/scheduling/schedule-utils";

export type AccountProfile = {
  id: string; full_name: string; email: string; phone: string | null;
  role: "student" | "teacher" | "consultant"; status: "active" | "inactive"; created_at: string;
};
export const accountLabels = { student: "Học viên", teacher: "Giáo viên", consultant: "Tư vấn viên" };
type CurrentClass = { id: string; name: string; course_name: string; status: "pending" | "ongoing"; study_pattern?: StudyPattern; shift_code?: ShiftCode };
type LockBlockers = {
  class_count: number; session_count: number;
  classes: { id: string; name: string; status: "pending" | "ongoing" }[];
  sessions: { id: string; class_name: string; session_date: string; shift_code: ShiftCode; status: "scheduled" | "completed" }[];
};
type LearningAccount = AccountProfile & { current_classes: CurrentClass[]; current_class_count: number } & (
  { role: "student"; has_enrollments: boolean } |
  { role: "teacher"; has_assignments: boolean; lock_allowed: boolean; lock_blockers: LockBlockers }
);
export type Account = LearningAccount | (AccountProfile & { role: "consultant" });
export type AccountInput = { full_name: string; phone: string | null };
type Enrollment = {
  id: string; class_id: string; class_name: string; course_name: string; class_status: "pending" | "ongoing" | "completed" | "cancelled";
  status: "active" | "cancelled"; enrolled_at: string; cancelled_at: string | null;
};
type AssignmentHistory = Omit<Enrollment, "enrolled_at"> & { created_at: string; study_pattern: StudyPattern; shift_code: ShiftCode };
const classLabels = { pending: "Chờ mở", ongoing: "Đang học", completed: "Đã kết thúc", cancelled: "Đã hủy" };
const normalizeName = (name: string) => name.trim().replace(/\s+/gu, " ");
const errorClass = "rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800";

export const dateLabel = (value: string) => new Intl.DateTimeFormat("vi-VN", {
  day: "2-digit", month: "2-digit", year: "numeric", timeZone: "Asia/Ho_Chi_Minh",
}).format(new Date(value));
const assignmentTime = (value: string) => new Intl.DateTimeFormat("vi-VN", {
  dateStyle: "short", timeStyle: "short", timeZone: "Asia/Ho_Chi_Minh",
}).format(new Date(value));
export function accountError(error: unknown): string {
  if (error instanceof TypeError) return "Không kết nối được máy chủ. Vui lòng kiểm tra kết nối và thử lại.";
  if (error instanceof ApiError && error.status === 503) return "Hệ thống đang bận. Vui lòng thử lại; dữ liệu đang nhập được giữ nguyên.";
  if (error instanceof ApiError && error.status === 403) return "Bạn không có quyền quản lý tài khoản này.";
  if (error instanceof ApiError && error.detail && typeof error.detail === "object" && "message" in error.detail && typeof error.detail.message === "string") return error.detail.message;
  return error instanceof Error ? error.message : "Không thể xử lý thông tin tài khoản. Vui lòng thử lại.";
}
export function AccountAvatar({ name, large = false }: { name: string; large?: boolean }) {
  const initials = name.trim().split(/\s+/u).slice(-2).map((word) => Array.from(word)[0] ?? "").join("").toLocaleUpperCase("vi-VN");
  return <span aria-hidden="true" className={`grid shrink-0 place-items-center rounded-full bg-pororo-hover font-bold ${large ? "h-14 w-14 text-lg" : "h-10 w-10 text-xs"}`}>{initials}</span>;
}
export function AccountStatus({ status }: { status: AccountProfile["status"] }) {
  return <span className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-3 py-1 text-xs font-semibold ${status === "active" ? "bg-green-100 text-green-800" : "bg-red-100 text-red-800"}`}>
    <span aria-hidden="true" className={`h-1.5 w-1.5 rounded-full ${status === "active" ? "bg-green-600" : "bg-red-600"}`} />{status === "active" ? "Hoạt động" : "Đã khóa"}
  </span>;
}
export function CurrentClasses({ account }: { account: Account }) {
  if (account.role === "consultant") return null;
  const hasHistory = account.role === "student" ? account.has_enrollments : account.has_assignments;
  if (!account.current_class_count) return <span className="text-xs text-pororo-ink/75">{hasHistory ? "Không có lớp hiện tại" : account.role === "student" ? "Chưa ghi danh" : "Chưa phân công"}</span>;
  const shown = account.current_classes.slice(0, 2);
  return <div className="flex max-w-60 flex-wrap gap-1.5">
    {shown.map((item) => <span key={item.id} className="min-w-0 max-w-full break-words rounded-lg bg-pororo-hover px-2.5 py-1 text-xs font-semibold">{item.name}</span>)}
    {account.current_class_count > shown.length && <span className="text-xs text-pororo-ink/75">+{account.current_class_count - shown.length} lớp khác</span>}
  </div>;
}

export function AccountForm({ account, onClose, onSave }: {
  account: AccountProfile; onClose: () => void; onSave: (data: AccountInput) => Promise<void>;
}) {
  const label = accountLabels[account.role].toLocaleLowerCase("vi-VN");
  const [form, setForm] = useState({ full_name: account.full_name, phone: account.phone ?? "" });
  const [errors, setErrors] = useState<Partial<Record<keyof AccountInput, string>>>({});
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const [discard, setDiscard] = useState(false);
  const submitting = useRef(false);
  const formRef = useRef<HTMLFormElement>(null);
  const formId = useId();
  const dirty = form.full_name !== account.full_name || form.phone !== (account.phone ?? "");
  function close() {
    if (submitting.current) return;
    if (dirty) setDiscard(true); else onClose();
  }
  function focusError() { window.requestAnimationFrame(() => formRef.current?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus()); }
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting.current) return;
    const full_name = normalizeName(form.full_name);
    const phone = form.phone.trim() || null;
    const next: typeof errors = {};
    if (Array.from(full_name).length < 2 || Array.from(full_name).length > 150) next.full_name = "Nhập họ và tên từ 2 đến 150 ký tự.";
    if (phone && Array.from(phone).length > 20) next.phone = "Số điện thoại tối đa 20 ký tự.";
    setErrors(next); setError("");
    if (Object.keys(next).length) { focusError(); return; }
    submitting.current = true; setSaving(true);
    try { await onSave({ full_name, phone }); }
    catch (failure) {
      if (failure instanceof ApiError && failure.status === 422 && Array.isArray(failure.detail)) {
        for (const item of failure.detail) {
          const field = item.loc?.at(-1);
          if (field === "full_name") next.full_name = "Họ và tên chưa hợp lệ; nhập từ 2 đến 150 ký tự.";
          if (field === "phone") next.phone = "Số điện thoại chưa hợp lệ; tối đa 20 ký tự.";
        }
        setErrors(next); focusError();
      }
      setError(accountError(failure));
    } finally { submitting.current = false; setSaving(false); }
  }
  return <>
    <Modal title={`Chỉnh sửa thông tin ${label}`} busy={saving} onClose={close} footer={<>
      <Button variant="secondary" disabled={saving} onClick={close}>Đóng</Button>
      <Button type="submit" form={formId} disabled={saving}>{saving ? "Đang lưu…" : "Lưu thay đổi"}</Button>
    </>}>
      <form id={formId} ref={formRef} noValidate onSubmit={save} className="space-y-4">
        <fieldset disabled={saving} className="space-y-4">
          <FormField id="student-name" label="Họ và tên" required error={errors.full_name}>
            <Input id="student-name" name="full_name" autoComplete="name" required value={form.full_name} aria-invalid={Boolean(errors.full_name)} aria-describedby={errors.full_name ? "student-name-error" : undefined}
              onChange={(event) => { setForm((current) => ({ ...current, full_name: event.target.value })); setErrors((current) => ({ ...current, full_name: undefined })); setError(""); }} />
          </FormField>
          <FormField id="student-phone" label="Số điện thoại" error={errors.phone}>
            <Input id="student-phone" name="phone" type="tel" autoComplete="tel" value={form.phone} aria-invalid={Boolean(errors.phone)} aria-describedby={errors.phone ? "student-phone-error" : undefined}
              onChange={(event) => { setForm((current) => ({ ...current, phone: event.target.value })); setErrors((current) => ({ ...current, phone: undefined })); setError(""); }} />
          </FormField>
          <FormField id="student-email" label="Email đăng nhập">
            <Input id="student-email" type="email" readOnly value={account.email} aria-describedby="student-email-hint" className="bg-pororo-content!" />
            <p id="student-email-hint" className="text-xs text-pororo-ink/75">Không thể thay đổi email đăng nhập tại đây.</p>
          </FormField>
        </fieldset>
        {error && <p role="alert" className={errorClass}>{error}</p>}
      </form>
    </Modal>
    {discard && <ConfirmDialog title="Bỏ thay đổi chưa lưu?" size="compact" confirmLabel="Bỏ thay đổi" cancelLabel="Tiếp tục chỉnh sửa" onClose={() => setDiscard(false)} onConfirm={onClose}><p className="text-sm">Thông tin {label} đang chỉnh sửa chưa được lưu.</p></ConfirmDialog>}
  </>;
}

export function AccountDetails({ token, account, onClose, onEdit }: {
  token: string; account: Account; onClose: () => void; onEdit: () => void;
}) {
  const title = accountLabels[account.role];
  return <Modal title={`Chi tiết ${title.toLocaleLowerCase("vi-VN")}`} onClose={onClose} footer={<>
    <Button variant="secondary" onClick={onClose}>Đóng</Button><Button onClick={onEdit}>Chỉnh sửa thông tin</Button>
  </>}>
    <div className="space-y-5 text-sm">
      <div className="flex items-center gap-3"><AccountAvatar name={account.full_name} large /><div className="min-w-0"><h3 className="break-words text-lg font-bold">{account.full_name}</h3><p className="my-1 text-xs text-pororo-ink/75">{title}</p><AccountStatus status={account.status} /></div></div>
      <section><h3 className="mb-3 font-bold">Thông tin cá nhân</h3><dl className="grid gap-x-5 gap-y-3 rounded-lg bg-pororo-content p-4 sm:grid-cols-2">
        {[["Họ và tên", account.full_name], ["Email", account.email], ["Số điện thoại", account.phone?.trim() || "Chưa cập nhật"], ["Ngày đăng ký", dateLabel(account.created_at)]].map(([label, value]) => <div key={label} className="min-w-0"><dt className="text-xs text-pororo-ink/75">{label}</dt><dd className="mt-1 break-words">{value}</dd></div>)}
      </dl></section>
      {account.role !== "consultant" && <AccountLearningInfo token={token} account={account} />}
    </div>
  </Modal>;
}

function AccountLearningInfo({ token, account }: { token: string; account: LearningAccount }) {
  const teacher = account.role === "teacher";
  const historyLabel = teacher ? "Lịch sử phân công theo lớp" : "Lịch sử ghi danh";
  const [data, setData] = useState<{ items: (Enrollment | AssignmentHistory)[]; total: number }>({ items: [], total: 0 });
  const [query, setQuery] = useState({ offset: 0, limit: 10 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    let redirected = false;
    const params = new URLSearchParams({ limit: String(query.limit), offset: String(query.offset) });
    adminRequest<{ items: (Enrollment | AssignmentHistory)[]; total: number }>(token, `/${teacher ? "teachers" : "students"}/${account.id}/${teacher ? "assignments" : "enrollments"}?${params}`, { signal: controller.signal }).then((result) => {
      if (controller.signal.aborted) return;
      if (query.offset > 0 && query.offset >= result.total) {
        redirected = true;
        setQuery((current) => ({ ...current, offset: Math.max(0, Math.ceil(result.total / current.limit) - 1) * current.limit }));
        return;
      }
      setData(result); setError("");
    }).catch((failure) => { if (!controller.signal.aborted) { setData({ items: [], total: 0 }); setError(accountError(failure)); } })
      .finally(() => { if (!controller.signal.aborted && !redirected) setLoading(false); });
    return () => controller.abort();
  }, [token, account.id, teacher, query, revision]);

  return <>
      <section><h3 className="mb-3 font-bold">{teacher ? "Các lớp đang phụ trách" : "Các lớp hiện tại"}</h3>
        {account.current_class_count ? <ul className="divide-y divide-pororo-border rounded-lg border border-pororo-border px-4">
          {account.current_classes.map((item) => <li key={item.id} className="flex flex-wrap items-center justify-between gap-2 py-3"><div className="min-w-0"><p className="break-words font-semibold">{item.name}</p><p className="mt-0.5 break-words text-xs text-pororo-ink/75">{item.course_name}</p>{teacher && item.study_pattern && item.shift_code && <p className="mt-1 text-xs text-pororo-ink/75">{patternLabels[item.study_pattern]} · {shiftLabels[item.shift_code]}</p>}</div><span className="text-xs font-semibold">{classLabels[item.status]}</span></li>)}
        </ul> : <p className="text-pororo-ink/75">{(account.role === "teacher" ? account.has_assignments : account.has_enrollments) ? "Không có lớp hiện tại." : teacher ? "Giáo viên chưa được phân công lớp nào." : "Học viên chưa ghi danh lớp nào."}</p>}
      </section>
      <section aria-busy={loading}><h3 className="mb-3 font-bold">{historyLabel}</h3>
        {teacher && <p className="mb-3 text-xs text-pororo-ink/75">Lịch sử phân công không chứng minh đã thực tế giảng dạy. Hệ thống chưa lưu nguyên nhân riêng để phân biệt hủy, kết thúc hoặc thay thế.</p>}
        {loading ? <p role="status">Đang tải {historyLabel.toLocaleLowerCase("vi-VN")}…</p> : error ? <div role="alert" className={errorClass}><p>{error}</p><Button variant="secondary" className="mt-2" onClick={() => { setLoading(true); setRevision((value) => value + 1); }}>Thử tải lại</Button></div> : !data.items.length ? <p className="text-pororo-ink/75">Chưa có {historyLabel.toLocaleLowerCase("vi-VN")}.</p> : <ol className="divide-y divide-pororo-border">
          {data.items.map((item) => <li key={item.id} className="space-y-1 py-3 first:pt-0"><p className="break-words font-semibold">{item.class_name}</p><p className="break-words text-xs text-pororo-ink/75">{item.course_name} · {classLabels[item.class_status]}</p><p className="text-xs">{teacher ? "Phân công" : "Ngày ghi danh"}: {"enrolled_at" in item ? dateLabel(item.enrolled_at) : assignmentTime(item.created_at)} · {item.status === "active" ? "Đang hiệu lực" : teacher ? "Đã hủy / Kết thúc" : "Đã hủy"}</p>{item.cancelled_at && <p className="text-xs text-pororo-ink/75">{teacher ? "Kết thúc / Hủy" : "Ngày hủy"}: {teacher ? assignmentTime(item.cancelled_at) : dateLabel(item.cancelled_at)}</p>}</li>)}
        </ol>}
        <Pagination page={Math.floor(query.offset / query.limit) + 1} pageSize={query.limit} total={data.total} itemCount={data.items.length} loading={loading} disabled={loading || Boolean(error)} ariaLabel={`Phân trang ${historyLabel.toLocaleLowerCase("vi-VN")}`}
          onPageChange={(page) => { setLoading(true); setQuery((current) => ({ ...current, offset: (page - 1) * current.limit })); }} onPageSizeChange={(limit) => { setLoading(true); setQuery({ limit, offset: 0 }); }} />
      </section>
  </>;
}

export function AccountStatusDialog({ account, action, onClose, onConfirm }: {
  account: Account; action: "lock" | "unlock"; onClose: () => void; onConfirm: () => Promise<void>;
}) {
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [blocked, setBlocked] = useState<LockBlockers | null>(() => account.role === "teacher" && !account.lock_allowed ? account.lock_blockers : null);
  const submitting = useRef(false);
  const locking = action === "lock";
  const teacher = account.role === "teacher";
  const title = accountLabels[account.role];
  const label = title.toLocaleLowerCase("vi-VN");
  const changed = account.status !== (locking ? "active" : "inactive");
  async function confirm() {
    if (submitting.current || changed || (locking && blocked)) return;
    submitting.current = true; setSaving(true); setError("");
    try { await onConfirm(); }
    catch (failure) {
      setError(accountError(failure));
      if (teacher && failure instanceof ApiError && failure.detail && typeof failure.detail === "object" && "code" in failure.detail && failure.detail.code === "TEACHER_RESPONSIBILITIES" && "blockers" in failure.detail) setBlocked(failure.detail.blockers as LockBlockers);
    }
    finally { submitting.current = false; setSaving(false); }
  }
  if (teacher && locking && blocked) return <Modal title="Không thể khóa tài khoản giáo viên" onClose={onClose} footer={<Button variant="secondary" onClick={onClose}>Đóng</Button>}>
    <div className="space-y-4 text-sm">
      <p role="alert">Giáo viên <strong>{account.full_name}</strong> còn {blocked.class_count} phân công tại lớp chưa kết thúc và {blocked.session_count} buổi chưa xử lý. Vui lòng xử lý phân công hoặc lịch học trước khi khóa.</p>
      {blocked.classes.length > 0 && <section><h3 className="mb-2 font-bold">Lớp đang phụ trách</h3><ul className="space-y-1">{blocked.classes.map((item) => <li key={item.id}>{item.name} · {classLabels[item.status]}</li>)}</ul>{blocked.class_count > blocked.classes.length && <p className="mt-2 text-xs text-pororo-ink/75">Còn {blocked.class_count - blocked.classes.length} phân công khác.</p>}</section>}
      {blocked.sessions.length > 0 && <section><h3 className="mb-2 font-bold">Buổi cần xử lý</h3><ul className="space-y-2">{blocked.sessions.map((item) => <li key={item.id}>{item.class_name} · {dateLabel(item.session_date)}<span className="block text-xs text-pororo-ink/75">{shiftLabels[item.shift_code]} · {item.status === "completed" ? "Dữ liệu hoàn thành chưa có xác nhận" : "Buổi đang lên lịch, chưa được xử lý"}</span></li>)}</ul>{blocked.session_count > blocked.sessions.length && <p className="mt-2 text-xs text-pororo-ink/75">Còn {blocked.session_count - blocked.sessions.length} buổi khác. Kiểm tra toàn bộ các tuần liên quan.</p>}</section>}
      <p className="text-xs text-pororo-ink/75">Nếu lớp còn buổi đã lên lịch, nghiệp vụ hiện tại có thể chặn đổi/hủy phân công. Không tự hủy buổi đã diễn ra hoặc có điểm danh; cần xử lý đúng quy trình tại Lịch học.</p>
    </div>
  </Modal>;
  return <ConfirmDialog title={`${locking ? "Khóa" : "Mở khóa"} tài khoản ${label}`} size="compact" busy={saving} cancelLabel="Quay lại" confirmLabel={saving ? "Đang xử lý…" : locking ? "Xác nhận khóa" : "Xác nhận mở khóa"} confirmVariant={locking ? "danger" : "primary"} confirmDisabled={changed} onClose={onClose} onConfirm={confirm}>
    <div className="space-y-3 text-sm"><p>Bạn có chắc chắn muốn {locking ? "khóa" : "mở khóa"} tài khoản của <strong>{account.full_name}</strong>?</p>
      <p className="text-pororo-ink/75">{locking ? account.role === "consultant" ? "Tư vấn viên sẽ không thể đăng nhập vào hệ thống. Toàn bộ dữ liệu nghiệp vụ đã thực hiện trước đây vẫn được giữ nguyên." : teacher ? "Giáo viên sẽ không thể đăng nhập vào hệ thống. Toàn bộ lịch sử phân công và dữ liệu giảng dạy vẫn được giữ nguyên." : "Học viên sẽ không thể đăng nhập vào hệ thống. Thông tin ghi danh và toàn bộ dữ liệu học tập vẫn được giữ nguyên." : `${title} sẽ có thể đăng nhập lại bằng tài khoản và mật khẩu hiện tại.`}</p>
      {changed && <p role="alert" className={errorClass}>Trạng thái tài khoản đã thay đổi. Vui lòng đóng và tải lại hồ sơ.</p>}
      {error && <p role="alert" className={errorClass}>{error}</p>}
    </div>
  </ConfirmDialog>;
}
