"use client";

import { useEffect, useId, useRef, useState, type KeyboardEvent } from "react";
import { NavIcon } from "@/components/layout/admin-sidebar";
import { Button } from "@/components/ui/button";
import { DataTable } from "@/components/ui/data-table";
import { Input, Select } from "@/components/ui/form-controls";
import { FormField } from "@/components/ui/form-field";
import { Modal } from "@/components/ui/modal";
import { Pagination } from "@/components/ui/pagination";
import { focusRing, tableStyles } from "@/components/ui/styles";
import type { StudentRegistrationTab } from "@/features/portal/portal-menu";
import { registrationError, RequestStatusBadge } from "@/features/registration/registration-request-dialog";
import { requestStatusLabel } from "@/features/registration/registration-types";
import { formatDateTime, patternLabels, shiftLabels, type ShiftCode, type StudyPattern } from "@/features/scheduling/schedule-utils";
import { ApiError, apiRequest } from "@/lib/api/admin-api";

type Option = {
  id: string; name: string; code: string | null; program: string;
  standard_tuition: string; duration_months: number; total_sessions: number | null;
};
type OpenRequest = { id: string; courseName: string; status: string };
type Catalog = {
  items: Option[]; total: number; registration_block_reason: string | null;
};
type RequestRow = {
  id: string; requested_class_name: string | null; course_name: string; created_at: string; status: string;
  study_pattern: StudyPattern; shift_code: ShiftCode;
};
type RequestPage = { items: RequestRow[]; total: number; counts: Record<string, number> };
type RequestDetail = RequestRow & {
  study_pattern: StudyPattern; shift_code: ShiftCode; proposed_class_name: string | null; reviewed_at: string | null;
  enrollment_class_id: string | null; enrollment_class_name: string | null; enrollment_status: "active" | "cancelled" | null;
  enrollment_class_status: "pending" | "ongoing" | "completed" | "cancelled" | null;
  history: { id: string; action: string; to_status: string; created_at: string; note: string | null;
    old_study_pattern: StudyPattern | null; new_study_pattern: StudyPattern | null; old_shift_code: ShiftCode | null; new_shift_code: ShiftCode | null }[];
};

const catalogPath = "/student/registration-courses";
const requestsPath = "/student/registration-requests";
const catalogLimit = 9;
const initialFilters = { q: "", page: 1 };
const tabs = [{ id: "classes", label: "Tìm khóa học" }, { id: "requests", label: "Yêu cầu của tôi" }] as const;
const counts = ["pending", "approved", "rejected", "cancelled"];
const statuses = [...counts, "awaiting_student_confirmation", "student_confirmed"];
const statusLabel = (status: string) => status === "pending" ? "Chờ xếp lớp" : status === "approved" ? "Đã ghi danh" : requestStatusLabel(status);
const registrationNotice = "Trung tâm sẽ sắp xếp lớp học dựa trên nhu cầu đăng ký. Tư vấn viên sẽ liên hệ với bạn khi có lớp phù hợp.";
const changeNotice = "Nếu có nhu cầu thay đổi, vui lòng liên hệ tư vấn viên để được hỗ trợ.";
const columns = [
  { key: "index", label: "STT", className: "w-12 text-center" }, { key: "course", label: "Khóa học / Nguyện vọng" },
  { key: "date", label: "Ngày đăng ký", className: "whitespace-nowrap" }, { key: "status", label: "Trạng thái" },
  { key: "actions", label: "Thao tác", className: "text-center" },
];
const eventLabels: Record<string, string> = {
  dropout_marked: "Giáo viên đánh dấu bỏ học", dropout_reversed: "Giáo viên hoàn tác bỏ học",
  reservation_requested: "Gửi yêu cầu bảo lưu", reservation_approved: "Đã duyệt bảo lưu", reservation_rejected: "Đã từ chối bảo lưu", reservation_resumed: "Đã xếp lớp học lại", reservation_closed: "Đã kết thúc bảo lưu",
  class_cancelled: "Hủy lớp và cập nhật yêu cầu", course_deactivated: "Khóa học ngừng hoạt động — hủy yêu cầu",
  submit: "Học viên gửi yêu cầu", approve: "Trung tâm phê duyệt", reject: "Trung tâm từ chối", propose: "Trung tâm đề xuất lớp thay thế",
  assign: "Trung tâm xếp lớp và ghi danh", adjust_preferences: "Trung tâm điều chỉnh nguyện vọng theo thỏa thuận", cancel: "Trung tâm hủy yêu cầu theo thỏa thuận",
  confirm_proposal: "Học viên xác nhận lớp thay thế", reject_proposal: "Học viên từ chối lớp thay thế",
};
const fieldLabel = "space-y-1.5 text-sm font-semibold";
const cell = `${tableStyles.cell} align-middle py-2.5!`;

function useRegistrationRead<T>(token: string, path: string, revision: number, enabled = true) {
  const [settled, setSettled] = useState<{ token: string; scope: string; key: string; data: T | null; error: string } | null>(null);
  const scope = `${token}|${path}`;
  const key = `${scope}|${revision}`;
  const current = settled?.key === key;
  useEffect(() => {
    if (!enabled || current) return;
    const controller = new AbortController();
    apiRequest<T>(token, path, { signal: controller.signal }).then((data) => {
      if (!controller.signal.aborted) setSettled({ token, scope, key, data, error: "" });
    }).catch((failure: unknown) => {
      if (!controller.signal.aborted) setSettled({ token, scope, key, data: null, error: registrationError(failure) });
    });
    return () => controller.abort();
  }, [token, path, scope, key, enabled, current]);
  return {
    data: settled?.scope === scope ? settled.data : null,
    latest: settled?.token === token ? settled.data : null,
    error: current ? settled.error : "",
    loading: enabled && !current,
    fresh: current && !!settled.data,
  };
}

function LoadError({ message, onRetry }: { message: string; onRetry: () => void }) {
  return <div role="alert" className="flex flex-wrap items-center gap-3 rounded-lg bg-red-50 p-3 text-sm text-red-800">
    <p className="min-w-0 flex-1 wrap-anywhere">{message}</p><Button variant="secondary" onClick={onRetry}>Thử lại</Button>
  </div>;
}

function Facts({ entries }: { entries: [string, string | number][] }) {
  return <dl className="divide-y divide-pororo-border/70 text-sm">
    {entries.map(([label, value]) => <div key={label} className="grid grid-cols-[minmax(0,2fr)_minmax(0,3fr)] gap-3 py-2">
      <dt className="text-pororo-ink/75">{label}</dt><dd className="wrap-anywhere font-semibold">{value}</dd>
    </div>)}
  </dl>;
}

function courseFacts(item: Option): [string, string | number][] {
  return [
    ["Chương trình", item.program],
    ["Học phí", new Intl.NumberFormat("vi-VN", { style: "currency", currency: "VND" }).format(Number(item.standard_tuition))],
    ["Thời lượng", `${item.duration_months} tháng`],
    ["Tổng số buổi", item.total_sessions ?? "Chưa xác định"],
  ];
}

function RegistrationCard({ item, blocked, onRegister }: {
  item: Option; blocked: boolean; onRegister: (trigger: HTMLButtonElement) => void;
}) {
  return <article className="flex min-w-0 flex-col overflow-hidden rounded-2xl border border-pororo-border bg-pororo-card">
    <div className="flex min-w-0 items-start gap-3 border-b border-pororo-border bg-pororo-header p-4">
      <span className="grid size-11 shrink-0 place-items-center rounded-xl bg-pororo-hover text-pororo-active"><NavIcon name="book" /></span>
      <div className="min-w-0"><h3 className="wrap-anywhere text-xl font-extrabold">{item.name}</h3>{item.code && <p className="wrap-anywhere text-sm text-pororo-ink/75">Mã khóa học: {item.code}</p>}</div>
    </div>
    <div className="flex flex-1 flex-col gap-3 p-4">
      <Facts entries={courseFacts(item)} />
      <div className="mt-auto space-y-2">
        <Button className="w-full" disabled={blocked} aria-describedby={blocked ? "registration-block-reason" : undefined} onClick={(event) => onRegister(event.currentTarget)}>Đăng ký khóa học</Button>
      </div>
    </div>
  </article>;
}

function RequestDetails({ token, id, onClose, onViewClass }: { token: string; id: string; onClose: () => void; onViewClass: (id: string) => void }) {
  const [revision, setRevision] = useState(0);
  const { data, loading, error } = useRegistrationRead<RequestDetail>(token, `${requestsPath}/${id}`, revision);
  const rejection = data?.status === "rejected" ? data.history.find((event) => event.action === "reject") : undefined;
  const enrolledClassId = data?.enrollment_class_id;
  return <Modal title="Chi tiết yêu cầu đăng ký" onClose={onClose} footer={<Button variant="secondary" onClick={onClose}>Đóng</Button>}>
    {loading ? <p role="status">Đang tải chi tiết yêu cầu…</p> : error ? <LoadError message={error} onRetry={() => setRevision((value) => value + 1)} />
      : data && <div className="space-y-4 text-sm">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div><h3 className="wrap-anywhere text-lg font-bold">{data.course_name}</h3><p className="wrap-anywhere text-pororo-ink/75">{data.requested_class_name ?? "Chưa được xếp lớp"}</p></div>
          <RequestStatusBadge status={data.status} label={statusLabel(data.status)} wrap />
        </div>
        <Facts entries={[
          ["Ngày đăng ký", formatDateTime(data.created_at)], ["Lịch mong muốn", patternLabels[data.study_pattern]], ["Ca mong muốn", shiftLabels[data.shift_code]],
          ...(data.reviewed_at ? [[data.status === "approved" ? "Ngày phê duyệt" : "Ngày xử lý", formatDateTime(data.reviewed_at)] as [string, string]] : []),
          ...(data.proposed_class_name ? [["Lớp từng được đề xuất", data.proposed_class_name] as [string, string]] : []),
        ]} />
        {data.status === "pending" && <p className="rounded-lg bg-amber-50 p-3 text-amber-800">{registrationNotice}</p>}
        <p className="text-pororo-ink/75">{changeNotice}</p>
        {data.status === "approved" && <div className="space-y-2 rounded-lg bg-pororo-content p-3">
          {data.enrollment_class_name ? <><p>Lớp ghi danh <strong>{data.enrollment_class_name}</strong></p>
            <p className="font-semibold">{data.enrollment_status === "active" ? "Ghi danh còn hiệu lực" : "Đã hủy ghi danh"}</p></>
            : <p>Chưa có thông tin ghi danh cho yêu cầu này.</p>}
          {enrolledClassId && <Button variant="secondary" onClick={() => onViewClass(enrolledClassId)}>Xem lớp của tôi</Button>}
          {data.enrollment_status === "active" && <p className="font-semibold">{data.enrollment_class_status === "pending" ? "Chờ khai giảng" : data.enrollment_class_status === "ongoing" ? "Đang học" : data.enrollment_class_status === "completed" ? "Đã kết thúc" : "Chưa có trạng thái lớp"}</p>}
        </div>}
        {rejection?.note && <p className="whitespace-pre-wrap wrap-anywhere rounded-lg bg-red-50 p-3 text-red-800"><strong>Lý do từ chối</strong><br />{rejection.note}</p>}
        <div><h4 className="font-bold">Lịch sử xử lý</h4>
          {data.history.length === 0 ? <p className="mt-2 text-pororo-ink/75">Chưa có sự kiện được ghi nhận.</p> : <ol className="mt-2 border-l border-pororo-border pl-4">
            {data.history.map((event) => <li key={event.id} className="relative pb-3 last:pb-0 before:absolute before:-left-[21px] before:top-1.5 before:size-2 before:rounded-full before:bg-pororo-active">
              <p className="font-semibold">{eventLabels[event.action] ?? statusLabel(event.to_status)}</p>
              <time className="text-xs text-pororo-ink/75" dateTime={event.created_at}>{formatDateTime(event.created_at)}</time>
              {event.old_study_pattern && event.new_study_pattern && event.old_shift_code && event.new_shift_code && <p className="mt-1 text-xs">Trước: {patternLabels[event.old_study_pattern]} · {shiftLabels[event.old_shift_code]}<br />Sau: {patternLabels[event.new_study_pattern]} · {shiftLabels[event.new_shift_code]}</p>}
              {event.note && <p className="mt-1 whitespace-pre-wrap wrap-anywhere text-xs">Lý do: {event.note}</p>}
            </li>)}
          </ol>}
        </div>
      </div>}
  </Modal>;
}

export default function StudentRegistration({ token, tab, onTabChange, onViewClass }: {
  token: string; tab: StudentRegistrationTab; onTabChange: (tab: StudentRegistrationTab) => void; onViewClass: (id: string) => void;
}) {
  const [filters, setFilters] = useState(initialFilters);
  const [classSearch, setClassSearch] = useState("");
  const [requestView, setRequestView] = useState({ q: "", status: "", page: 1, limit: 10 });
  const [requestSearch, setRequestSearch] = useState("");
  const [catalogRevision, setCatalogRevision] = useState(0);
  const [requestRevision, setRequestRevision] = useState(0);
  const [confirm, setConfirm] = useState<Option | null>(null);
  const [desiredPattern, setDesiredPattern] = useState<StudyPattern | "">("");
  const [desiredShift, setDesiredShift] = useState<ShiftCode | "">("");
  const [validatePreferences, setValidatePreferences] = useState(false);
  const patternRef = useRef<HTMLSelectElement>(null);
  const shiftRef = useRef<HTMLSelectElement>(null);
  const preferenceId = useId();
  const [detailId, setDetailId] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState("");
  const [sent, setSent] = useState<OpenRequest | null>(null);
  const submitLock = useRef(false);
  const registrationTrigger = useRef<HTMLButtonElement | null>(null);
  const tabList = useRef<HTMLDivElement>(null);
  const tabId = useId();

  const classParams = new URLSearchParams({ q: filters.q, limit: String(catalogLimit), offset: String((filters.page - 1) * catalogLimit) });
  const requestParams = new URLSearchParams({ q: requestView.q, limit: String(requestView.limit), offset: String((requestView.page - 1) * requestView.limit) });
  if (requestView.status) requestParams.set("status", requestView.status);
  const catalog = useRegistrationRead<Catalog>(token, `${catalogPath}?${classParams}`, catalogRevision, tab === "classes");
  const requests = useRegistrationRead<RequestPage>(token, `${requestsPath}/summary?${requestParams}`, requestRevision, tab === "requests");
  const list = catalog.data;
  const page = requests.data;
  const blockedReason = catalog.fresh ? list?.registration_block_reason : sent ? "Bạn đang có yêu cầu chờ xếp lớp. Vui lòng liên hệ tư vấn viên nếu cần thay đổi." : list?.registration_block_reason;
  const currentOption = confirm && list?.items.find((item) => item.id === confirm.id);
  const canSend = catalog.fresh && !!currentOption && !blockedReason;
  const classPages = Math.max(1, Math.ceil((list?.total ?? 0) / catalogLimit));
  const requestPages = Math.max(1, Math.ceil((page?.total ?? 0) / requestView.limit));
  const hasRequests = Object.values(page?.counts ?? {}).some((count) => count > 0);

  function selectTab(value: StudentRegistrationTab) {
    if (tab !== value) { setDetailId(null); setConfirm(null); onTabChange(value); }
  }
  function openRequest(id: string) {
    tabList.current?.querySelectorAll<HTMLButtonElement>("[role=tab]")[1]?.focus();
    onTabChange("requests"); setDetailId(id);
  }
  function navigateTabs(event: KeyboardEvent<HTMLButtonElement>, index: number) {
    if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
    event.preventDefault();
    const next = event.key === "Home" ? 0 : event.key === "End" ? 1 : 1 - index;
    tabList.current?.querySelectorAll<HTMLButtonElement>("[role=tab]")[next]?.focus();
    selectTab(tabs[next].id);
  }
  function changeFilters(changes: Partial<typeof initialFilters>) { setFilters((value) => ({ ...value, page: 1, ...changes })); }
  function reloadClasses() { setCatalogRevision((value) => value + 1); }
  function reloadRequests() { setRequestRevision((value) => value + 1); }
  function closeRegistration() {
    if (submitLock.current) return;
    setConfirm(null);
    requestAnimationFrame(() => registrationTrigger.current?.focus());
  }
  async function submit() {
    if (submitLock.current || !confirm || !canSend) return;
    setValidatePreferences(true);
    if (!desiredPattern || !desiredShift) {
      (!desiredPattern ? patternRef : shiftRef).current?.focus();
      return;
    }
    submitLock.current = true; setSubmitting(true); setSubmitError(""); setSent(null);
    try {
      const result = await apiRequest<{ id: string; status: string }>(token, requestsPath, {
        method: "POST", body: JSON.stringify({ course_id: confirm.id, study_pattern: desiredPattern, shift_code: desiredShift }),
      });
      setSent({ id: result.id, courseName: confirm.name, status: result.status });
      setConfirm(null);
      reloadClasses(); reloadRequests();
    } catch (failure) {
      const uncertain = failure instanceof ApiError && (failure.status === 0 || failure.status >= 500);
      setSubmitError(registrationError(failure) + (uncertain ? " Hãy kiểm tra yêu cầu của bạn trước khi gửi lại." : ""));
      reloadClasses();
      reloadRequests();
    } finally {
      submitLock.current = false; setSubmitting(false);
    }
  }

  return <section className="space-y-4 text-pororo-ink">
    <div><h2 className="text-2xl font-extrabold sm:text-[28px]">Đăng ký học</h2>
      <p className="mt-1 text-sm text-pororo-ink/75">Chọn khóa học, gửi lịch và ca mong muốn, theo dõi yêu cầu đăng ký của bạn.</p></div>
    <div ref={tabList} role="tablist" aria-label="Đăng ký học" className="flex flex-wrap gap-1 border-b border-pororo-border">
      {tabs.map(({ id, label }, index) => <button key={id} id={`${tabId}-${id}`} type="button" role="tab" aria-selected={tab === id} aria-controls={`${tabId}-panel-${id}`}
        tabIndex={tab === id ? 0 : -1} onClick={() => selectTab(id)} onKeyDown={(event) => navigateTabs(event, index)}
        className={`border-b-2 px-4 py-3 text-sm font-semibold hover:bg-pororo-hover/40 ${focusRing} ${tab === id ? "border-pororo-active text-pororo-active" : "border-transparent text-pororo-ink/75"}`}>{label}</button>)}
    </div>
    {sent && <div className="flex flex-wrap items-center gap-3 rounded-lg border border-green-200 bg-green-50 p-3 text-sm text-green-800">
      <p role="status" className="min-w-0 flex-1 wrap-anywhere font-semibold">Đã đăng ký {sent.courseName} · Chờ xếp lớp. {registrationNotice}</p>
      {tab === "classes" && <Button variant="secondary" onClick={() => openRequest(sent.id)}>Yêu cầu của tôi</Button>}
    </div>}
    <div id={`${tabId}-panel-classes`} role="tabpanel" aria-labelledby={`${tabId}-classes`} hidden={tab !== "classes"} tabIndex={0} className={`min-w-0 ${focusRing}`}>
      {tab === "classes" && <div className="space-y-4">
        <form onSubmit={(event) => { event.preventDefault(); changeFilters({ q: classSearch.trim() }); }}
          className="grid items-end gap-3 rounded-2xl border border-pororo-border bg-white p-4 sm:grid-cols-[minmax(0,1fr)_auto]">
          <label className={fieldLabel}>Tìm khóa học<Input name="catalog-search" type="search" autoComplete="off" maxLength={150} value={classSearch} onChange={(event) => setClassSearch(event.target.value)} placeholder="Nhập tên, mã khóa học hoặc chương trình…" /></label>
          <div className="flex flex-wrap gap-2"><Button type="submit">Tìm</Button><Button variant="secondary" disabled={catalog.loading} onClick={reloadClasses}>Tải lại</Button></div>
        </form>
        {blockedReason && <div id="registration-block-reason" className="space-y-2 rounded-lg bg-amber-50 p-3 text-sm text-amber-800"><p role="status">{blockedReason}</p><Button variant="secondary" onClick={() => selectTab("requests")}>Yêu cầu của tôi</Button></div>}
        {catalog.error ? <LoadError message={catalog.error} onRetry={reloadClasses} /> : <>
          {catalog.loading && <p role="status" className="text-sm">Đang tải danh sách khóa học…</p>}
          {list?.items.length ? <div className="grid gap-4 [grid-template-columns:repeat(auto-fit,minmax(min(100%,24rem),1fr))]">
            {list.items.map((item) => <RegistrationCard key={item.id} item={item} blocked={Boolean(blockedReason) || !catalog.fresh}
              onRegister={(trigger) => { registrationTrigger.current = trigger; setSubmitError(""); setDesiredPattern(""); setDesiredShift(""); setValidatePreferences(false); setConfirm(item); }} />)}
          </div> : list && !catalog.loading && <div className="space-y-3 rounded-2xl border border-pororo-border bg-white p-4">
            <p role="status">{filters.page > classPages ? "Danh sách khóa học đã thay đổi." : "Không tìm thấy khóa học phù hợp."}</p>
            {filters.page > classPages ? <Button variant="secondary" onClick={() => changeFilters({ page: classPages })}>Về trang {classPages}</Button>
              : <Button variant="secondary" onClick={() => { setClassSearch(""); setFilters(initialFilters); }}>Xóa bộ lọc</Button>}
          </div>}
          {list && <nav aria-label="Phân trang danh sách khóa học" className="flex flex-wrap items-center justify-between gap-3 text-sm">
            <p aria-live="polite" className="tabular-nums">{list.total} khóa học · Trang {Math.min(filters.page, classPages)}/{classPages}</p>
            <div className="flex gap-2">
              <Button variant="secondary" disabled={filters.page <= 1 || catalog.loading} onClick={() => changeFilters({ page: filters.page - 1 })}>Trước</Button>
              <Button variant="secondary" disabled={filters.page >= classPages || catalog.loading} onClick={() => changeFilters({ page: filters.page + 1 })}>Sau</Button>
            </div>
          </nav>}
        </>}
      </div>}
    </div>
    <div id={`${tabId}-panel-requests`} role="tabpanel" aria-labelledby={`${tabId}-requests`} hidden={tab !== "requests"} tabIndex={0} className={`min-w-0 ${focusRing}`}>
      {tab === "requests" && <div className="space-y-4">
        <p className="text-sm text-pororo-ink/75">{changeNotice}</p>
        {requests.latest && <dl className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {counts.map((status) => <div key={status} className="flex items-center justify-between gap-3 rounded-xl border border-pororo-border bg-white p-4">
            <dt><RequestStatusBadge status={status} label={statusLabel(status)} /></dt><dd className="text-xl font-extrabold tabular-nums">{requests.latest?.counts[status] ?? 0}</dd>
          </div>)}
        </dl>}
        <section className="min-w-0 rounded-2xl border border-pororo-border bg-white [&_nav]:flex-wrap">
          <form onSubmit={(event) => { event.preventDefault(); setRequestView((value) => ({ ...value, q: requestSearch.trim(), page: 1 })); }}
            className="grid items-end gap-3 p-4 sm:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)] xl:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)_auto]">
            <label className={fieldLabel}>Tìm lớp hoặc khóa học<Input name="request-search" type="search" autoComplete="off" maxLength={150} value={requestSearch} onChange={(event) => setRequestSearch(event.target.value)} placeholder="Nhập tên lớp hoặc khóa học…" /></label>
            <label className={fieldLabel}>Trạng thái<Select name="my-request-status" value={requestView.status} onChange={(event) => setRequestView({ ...requestView, status: event.target.value, page: 1 })}>
              <option value="">Tất cả</option>{statuses.map((status) => <option key={status} value={status}>{statusLabel(status)}</option>)}
            </Select></label>
            <div className="flex flex-wrap gap-2"><Button type="submit">Tìm</Button><Button variant="secondary" disabled={requests.loading} onClick={reloadRequests}>Tải lại</Button></div>
          </form>
          <DataTable caption="Yêu cầu đăng ký của tôi" columns={columns} scrollLabel="Bảng yêu cầu đăng ký, cuộn ngang để xem đủ các cột">
            {requests.error ? <tr><td colSpan={columns.length} className="p-4"><LoadError message={requests.error} onRetry={reloadRequests} /></td></tr>
              : requests.loading ? <tr><td colSpan={columns.length} className="p-4" role="status">Đang tải yêu cầu đăng ký…</td></tr>
                : page?.items.length ? page.items.map((item, index) => <tr key={item.id} className={tableStyles.row}>
                  <td className={`${tableStyles.indexCell} tabular-nums`}>{(requestView.page - 1) * requestView.limit + index + 1}</td>
                  <td className={cell}><p className="wrap-anywhere font-semibold">{item.course_name}</p><p className="wrap-anywhere text-xs text-pororo-ink/75">{patternLabels[item.study_pattern]} · {shiftLabels[item.shift_code]}</p><p className="wrap-anywhere text-xs text-pororo-ink/75">{item.requested_class_name ?? "Chưa được xếp lớp"}</p></td>
                  <td className={`${cell} whitespace-nowrap tabular-nums`}><time dateTime={item.created_at}>{formatDateTime(item.created_at)}</time></td>
                  <td className={cell}><RequestStatusBadge status={item.status} label={statusLabel(item.status)} /></td>
                  <td className={tableStyles.actionCell}><Button variant="secondary" onClick={() => setDetailId(item.id)} aria-label={`Chi tiết đăng ký ${item.course_name}`}>Chi tiết</Button></td>
                </tr>) : <tr><td colSpan={columns.length} className="space-y-2 p-4">
                  <p>{hasRequests ? "Không có yêu cầu phù hợp trong trang này." : "Bạn chưa gửi yêu cầu đăng ký khóa học nào."}</p>
                  {!hasRequests && <Button variant="secondary" onClick={() => selectTab("classes")}>Tìm khóa học</Button>}
                  {requestView.page > requestPages && <Button variant="secondary" onClick={() => setRequestView({ ...requestView, page: requestPages })}>Về trang {requestPages}</Button>}
                </td></tr>}
          </DataTable>
          {page && requestView.page <= requestPages && <Pagination page={requestView.page} pageSize={requestView.limit} total={page.total} itemCount={page.items.length}
            loading={requests.loading} ariaLabel="Phân trang yêu cầu đăng ký" onPageChange={(value) => setRequestView({ ...requestView, page: value })}
            onPageSizeChange={(limit) => setRequestView({ ...requestView, page: 1, limit })} />}
        </section>
      </div>}
    </div>
    {tab === "classes" && confirm && <Modal title="Đăng ký khóa học" busy={submitting} onClose={closeRegistration} footer={<div className="flex flex-wrap justify-end gap-2">
      <Button variant="secondary" disabled={submitting} onClick={closeRegistration}>Hủy</Button>
      <Button disabled={submitting || !canSend} onClick={submit}>{submitting ? "Đang gửi…" : "Gửi đăng ký"}</Button>
    </div>}>
      <div className="space-y-4 text-sm">
        <div><h3 className="wrap-anywhere text-lg font-bold">{confirm.name}</h3>{confirm.code && <p className="wrap-anywhere text-pororo-ink/75">Mã khóa học: {confirm.code}</p>}</div>
        <Facts entries={courseFacts(currentOption || confirm)} />
        <fieldset disabled={submitting} className="grid gap-4 sm:grid-cols-2">
          <legend className="mb-3 font-bold">Nguyện vọng học tập</legend>
          <FormField id={`${preferenceId}-pattern`} label="Lịch mong muốn" error={validatePreferences && !desiredPattern ? "Vui lòng chọn lịch mong muốn." : ""}>
            <Select ref={patternRef} id={`${preferenceId}-pattern`} name="study_pattern" required value={desiredPattern} aria-invalid={validatePreferences && !desiredPattern} aria-describedby={validatePreferences && !desiredPattern ? `${preferenceId}-pattern-error` : undefined} onChange={(event) => setDesiredPattern(event.target.value as StudyPattern | "")}>
              <option value="">Chọn lịch học</option>{Object.entries(patternLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </Select>
          </FormField>
          <FormField id={`${preferenceId}-shift`} label="Ca mong muốn" error={validatePreferences && !desiredShift ? "Vui lòng chọn ca mong muốn." : ""}>
            <Select ref={shiftRef} id={`${preferenceId}-shift`} name="shift_code" required value={desiredShift} aria-invalid={validatePreferences && !desiredShift} aria-describedby={validatePreferences && !desiredShift ? `${preferenceId}-shift-error` : undefined} onChange={(event) => setDesiredShift(event.target.value as ShiftCode | "")}>
              <option value="">Chọn ca học</option>{Object.entries(shiftLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </Select>
          </FormField>
        </fieldset>
        <p aria-live="polite">Nguyện vọng: <strong>{desiredPattern ? patternLabels[desiredPattern] : "Chưa chọn lịch"} · {desiredShift ? shiftLabels[desiredShift] : "Chưa chọn ca"}</strong>. Đây là nhu cầu mong muốn, chưa phải lịch chính thức của lớp.</p>
        <p className="rounded-lg bg-pororo-header p-3">{registrationNotice}</p>
        {submitError && <p role="alert" className="rounded-lg bg-red-50 p-3 text-red-800">{submitError}</p>}
        {catalog.error && <LoadError message={catalog.error} onRetry={reloadClasses} />}
        {catalog.fresh && !canSend && <p role="status" className="rounded-lg bg-amber-50 p-3 text-amber-800">{blockedReason ?? "Điều kiện đăng ký khóa học đã thay đổi. Hãy quay lại danh sách để xem trạng thái mới."}</p>}
      </div>
    </Modal>}
    {tab === "requests" && detailId && <RequestDetails key={detailId} token={token} id={detailId} onClose={() => setDetailId(null)} onViewClass={onViewClass} />}
  </section>;
}
