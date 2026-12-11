"use client";

import { useEffect, useId, useRef, useState, type KeyboardEvent } from "react";
import { Button } from "@/components/ui/button";
import { focusRing } from "@/components/ui/styles";
import { loadApiOptions } from "@/lib/api/admin-api";
import AdminRegistrationRequests, { type RequestView } from "./admin-registration-requests";
import AdminEnrollmentList, { type EnrollmentView } from "./admin-enrollment-list";
import { registrationError } from "./registration-request-dialog";
import type { RegistrationClassOption } from "./registration-types";
import ReservationManager from "@/features/reservations/reservation-manager";

type EnrollmentTab = "registration-requests" | "enrollments" | "course-reservations";
const tabs: readonly { view: EnrollmentTab; label: string }[] = [
  { view: "registration-requests", label: "Nhu cầu đăng ký" },
  { view: "enrollments", label: "Danh sách ghi danh" },
  { view: "course-reservations", label: "Bảo lưu" },
];

type EnrollmentManagerProps = {
  token: string; activeView: EnrollmentTab; onNavigate: (view: EnrollmentTab) => void;
};
export default function AdminEnrollmentManager(props: EnrollmentManagerProps) {
  return <StaffEnrollmentManager {...props} role="admin" />;
}

export function StaffEnrollmentManager({ token, activeView, onNavigate, role }: EnrollmentManagerProps & {
  role: "admin" | "consultant";
}) {
  const [requestView, setRequestView] = useState<RequestView>({ q: "", classId: "", courseId: "", pattern: "", shift: "", status: "pending", page: 1, limit: 10 });
  const [requestSearch, setRequestSearch] = useState("");
  const [enrollmentView, setEnrollmentView] = useState<EnrollmentView>({ q: "", courseId: "", classId: "", status: "", page: 1, limit: 10 });
  const [enrollmentSearch, setEnrollmentSearch] = useState("");
  const [classes, setClasses] = useState<RegistrationClassOption[]>([]);
  const [classLoading, setClassLoading] = useState(true);
  const [classError, setClassError] = useState("");
  const [classRevision, setClassRevision] = useState(0);
  const tabId = useId();
  const tabList = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const controller = new AbortController();
    const options = role === "admin"
      ? loadApiOptions<RegistrationClassOption>(token, "/admin/classes?sort_by=name&sort_order=asc", controller.signal)
      : loadApiOptions<RegistrationClassOption>(token, "/staff/enrollment-classes", controller.signal);
    options.then((options) => {
      if (!controller.signal.aborted) { setClasses(options); setClassError(""); }
    }).catch((failure) => { if (!controller.signal.aborted) setClassError(registrationError(failure)); })
      .finally(() => { if (!controller.signal.aborted) setClassLoading(false); });
    return () => controller.abort();
  }, [token, role, classRevision]);

  function select(view: EnrollmentTab) { if (view !== activeView) onNavigate(view); }
  function navigateTabs(event: KeyboardEvent<HTMLButtonElement>, index: number) {
    if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
    event.preventDefault();
    const next = event.key === "Home" ? 0 : event.key === "End" ? tabs.length - 1
      : (index + (event.key === "ArrowRight" ? 1 : -1) + tabs.length) % tabs.length;
    tabList.current?.querySelectorAll<HTMLButtonElement>("[role=tab]")[next]?.focus();
    select(tabs[next].view);
  }

  return <section className="min-w-0 space-y-4 text-pororo-ink [&_th]:px-3 [&_th]:py-3 [&_td]:px-3 [&_td]:py-3">
    <div><h2 className="text-xl font-extrabold sm:text-2xl">{role === "admin" ? "Quản lý ghi danh" : "Ghi danh"}</h2><p className="mt-1 text-sm text-pororo-ink/75">Nhu cầu đăng ký, xếp lớp và hồ sơ học viên.</p></div>
    <div ref={tabList} role="tablist" aria-label="Quản lý ghi danh" className="flex gap-1 overflow-x-auto border-b border-pororo-border">
      {tabs.map((tab, index) => <button key={tab.view} id={`${tabId}-${tab.view}`} type="button" role="tab" aria-selected={activeView === tab.view}
        aria-controls={`${tabId}-panel-${tab.view}`} tabIndex={activeView === tab.view ? 0 : -1}
        className={`shrink-0 border-b-2 px-4 py-3 text-sm font-semibold hover:bg-pororo-hover/40 ${focusRing} ${activeView === tab.view ? "border-pororo-active text-pororo-active" : "border-transparent text-pororo-ink/70"}`}
        onClick={() => select(tab.view)} onKeyDown={(event) => navigateTabs(event, index)}>{tab.label}</button>)}
    </div>
    {classError && <div role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">Không thể tải bộ lọc và thông tin lớp: {classError} <Button variant="secondary" disabled={classLoading} onClick={() => { setClassLoading(true); setClassError(""); setClassRevision((value) => value + 1); }}>Thử tải lại lớp</Button></div>}
    {tabs.map((tab) => <div key={tab.view} id={`${tabId}-panel-${tab.view}`} role="tabpanel" aria-labelledby={`${tabId}-${tab.view}`} hidden={activeView !== tab.view} tabIndex={0} className={`min-w-0 ${focusRing}`}>
      {activeView !== tab.view ? null : tab.view === "registration-requests"
        ? <AdminRegistrationRequests token={token} role={role} view={requestView} setView={setRequestView} search={requestSearch} setSearch={setRequestSearch} classes={classes} classLoading={classLoading} onClassCreated={() => { setClassLoading(true); setClassRevision((value) => value + 1); }} />
        : tab.view === "course-reservations" ? <ReservationManager token={token} role={role} />
          : <AdminEnrollmentList token={token} role={role} view={enrollmentView} setView={setEnrollmentView} search={enrollmentSearch} setSearch={setEnrollmentSearch} classes={classes} classLoading={classLoading} />}
    </div>)}
  </section>;
}
