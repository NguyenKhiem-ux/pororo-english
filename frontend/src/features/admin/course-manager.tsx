"use client";

import { ActionMenuTrigger } from "@/components/ui/action-menu";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/form-controls";
import { DataTable } from "@/components/ui/data-table";
import { Pagination } from "@/components/ui/pagination";
import { tableStyles } from "@/components/ui/styles";
import { Modal } from "@/components/ui/modal";

import { useCallback, useEffect, useRef, useState } from "react";
import { adminRequest } from "@/lib/api/admin-api";
import { CourseFormModal, DetailModal, DeleteModal, RowMenu, errorMessage, courseColumns, score, type Course, type CourseInput, type ModalState } from "./course-ui";

const sortOptions = {
  newest: { label: "Mới nhất", sort_by: "created_at", sort_order: "desc" },
  oldest: { label: "Cũ nhất", sort_by: "created_at", sort_order: "asc" },
  name_asc: { label: "Tên A–Z", sort_by: "name", sort_order: "asc" },
  name_desc: { label: "Tên Z–A", sort_by: "name", sort_order: "desc" },
} as const;

type Query = { q: string; status: "" | Course["status"]; sort: keyof typeof sortOptions; limit: number; offset: number };
type CourseList = { items: Course[]; total: number };
type Modal = { kind: ModalState["kind"]; course?: Course; id?: string; loading?: boolean; error?: string };

export default function CourseManager({ token }: { token: string }) {
  const [courses, setCourses] = useState<Course[]>([]);
  const [total, setTotal] = useState(0);
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState<Query>({ q: "", status: "", sort: "newest", limit: 10, offset: 0 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [modal, setModal] = useState<Modal | null>(null);
  const [menu, setMenu] = useState<{ course: Course; anchor: HTMLButtonElement } | null>(null);
  const [toast, setToast] = useState("");
  const detailController = useRef<AbortController | null>(null);
  const closeMenu = useCallback(() => setMenu(null), []);

  useEffect(() => {
    const controller = new AbortController();
    let redirected = false;
    const sort = sortOptions[query.sort];
    const params = new URLSearchParams({
      q: query.q, limit: String(query.limit), offset: String(query.offset),
      sort_by: sort.sort_by, sort_order: sort.sort_order,
    });
    if (query.status) params.set("status", query.status);
    adminRequest<CourseList>(token, `/courses?${params}`, { signal: controller.signal })
      .then((data) => {
        if (controller.signal.aborted) return;
        // An edited status or deletion can remove the final row on this page.
        if (query.offset > 0 && query.offset >= data.total) {
          redirected = true;
          setQuery((current) => ({ ...current, offset: Math.max(0, Math.ceil(data.total / query.limit) - 1) * query.limit }));
          return;
        }
        setCourses(data.items);
        setTotal(data.total);
        setError("");
      })
      .catch((failure: unknown) => {
        if (controller.signal.aborted) return;
        setCourses([]);
        setTotal(0);
        setError(errorMessage(failure));
      })
      .finally(() => { if (!controller.signal.aborted && !redirected) setLoading(false); });
    return () => controller.abort();
  }, [token, query]);

  useEffect(() => () => detailController.current?.abort(), []);
  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(""), 4000);
    return () => window.clearTimeout(timer);
  }, [toast]);

  function changeQuery(change: Partial<Query>) {
    setLoading(true);
    setError("");
    setMenu(null);
    setQuery((current) => ({ ...current, ...change }));
  }
  function closeModal() {
    detailController.current?.abort();
    setModal(null);
  }
  async function openCourse(kind: ModalState["kind"], id: string) {
    detailController.current?.abort();
    const controller = new AbortController();
    detailController.current = controller;
    setModal({ kind, id, loading: true });
    try {
      const course = await adminRequest<Course>(token, `/courses/${id}`, { signal: controller.signal });
      if (!controller.signal.aborted) setModal({ kind, id, course });
    } catch (failure) {
      if (!controller.signal.aborted) setModal({ kind, id, error: errorMessage(failure) });
    }
  }
  async function save(data: CourseInput) {
    const course = modal?.course;
    await adminRequest<Course>(token, course ? `/courses/${course.id}` : "/courses", {
      method: course ? "PUT" : "POST", body: JSON.stringify(data),
    });
    closeModal();
    setToast(course ? "Đã cập nhật khóa học." : "Đã thêm khóa học.");
    changeQuery({ offset: course ? query.offset : 0 });
  }
  async function remove(reason: string) {
    if (!modal?.course) return;
    await adminRequest<void>(token, `/courses/${modal.course.id}`, { method: "DELETE", body: JSON.stringify({ reason }) });
    closeModal();
    setToast("Đã xóa khóa học khỏi danh sách, dữ liệu lịch sử được giữ lại.");
    changeQuery({});
  }

  const currentPage = Math.floor(query.offset / query.limit) + 1;
  const noResults = Boolean(query.q || query.status);

  return <section className="space-y-6 text-pororo-ink">
    <div className="flex flex-wrap items-center justify-between gap-4">
      <div><h2 className="text-2xl font-extrabold sm:text-[28px]">Quản lý khóa học</h2><p className="mt-2 text-sm text-pororo-ink/75">Quản lý chương trình, số buổi học và điểm chuẩn đầu ra.</p></div>
      <Button type="button"  onClick={() => setModal({ kind: "form" })}><span aria-hidden="true" className="mr-2 text-lg leading-none">+</span>Thêm khóa học</Button>
    </div>
    <section aria-label="Danh sách khóa học" aria-busy={loading} className="rounded-2xl border border-pororo-border bg-white">
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-pororo-border p-4 sm:p-5">
        <div className="relative min-w-0 flex-[1_1_280px]">
          <label htmlFor="course-search" className="sr-only">Tìm theo mã, tên khóa học hoặc chương trình</label>
          <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" className="pointer-events-none absolute left-3.5 top-3 h-5 w-5 stroke-current text-pororo-ink/65" strokeWidth="1.8" strokeLinecap="round"><circle cx="10.5" cy="10.5" r="6.5" /><path d="m16 16 4 4" /></svg>
          <Input id="course-search" name="course-search" autoComplete="off" value={search} maxLength={150} placeholder="Tìm mã, tên khóa học, chương trình…" onChange={(event) => {
            setSearch(event.target.value);
            changeQuery({ q: event.target.value.trim(), offset: 0 });
          }} className="pl-11" />
        </div>
        <div className="flex flex-wrap items-center gap-4">
          <label className="flex items-center gap-3 whitespace-nowrap text-sm font-medium">Trạng thái
            <Select value={query.status} onChange={(event) => changeQuery({ status: event.target.value as Query["status"], offset: 0 })} className="w-auto!">
              <option value="">Tất cả</option><option value="active">Hoạt động</option><option value="inactive">Ngừng hoạt động</option>
            </Select>
          </label>
          <label className="flex items-center gap-3 whitespace-nowrap text-sm font-medium">Sắp xếp
            <Select name="course-sort" value={query.sort} onChange={(event) => changeQuery({ sort: event.target.value as Query["sort"], offset: 0 })} className="w-auto!">
              {Object.entries(sortOptions).map(([value, option]) => <option key={value} value={value}>{option.label}</option>)}
            </Select>
          </label>
        </div>
      </div>
      <DataTable caption="Danh sách khóa học" columns={courseColumns}>
            {!loading && !error && courses.map((course, index) => <tr key={course.id} className={tableStyles.row}>
              <td className={`${tableStyles.indexCell} lg:py-2.5`}>{query.offset + index + 1}</td>
              <td className={`${tableStyles.cell} lg:py-2.5`}><p className="break-words font-semibold">{course.name}</p><p className="mt-1 break-words text-xs text-pororo-ink/70 lg:mt-0.5">{course.code ?? "Chưa cấu hình mã"} · {course.program}</p></td>
              <td className={`${tableStyles.numberCell} lg:py-2.5`}>{course.total_sessions ?? "—"}</td>
              <td className={`${tableStyles.numberCell} lg:py-2.5`}>{score(course.passing_score)}</td>
              <td className={`${tableStyles.cell} lg:py-2.5`}>
                <span className={`inline-flex items-center gap-2 whitespace-nowrap rounded-full px-3 py-1 text-xs font-semibold ${course.status === "active" ? "bg-green-100 text-green-800" : "bg-slate-100 text-slate-600"}`}>
                  <span aria-hidden="true" className={`h-2 w-2 shrink-0 rounded-full ${course.status === "active" ? "bg-green-600" : "bg-slate-500"}`} />
                  {course.status === "active" ? "Hoạt động" : "Ngừng hoạt động"}
                </span>
              </td>
              <td className={`${tableStyles.actionCell} lg:py-2.5`}><ActionMenuTrigger aria-label={`Thao tác ${course.name}`} aria-expanded={menu?.course.id === course.id} aria-controls={menu?.course.id === course.id ? "course-row-menu" : undefined}
                                onClick={(event) => setMenu(menu?.course.id === course.id ? null : { course, anchor: event.currentTarget })} /></td>
            </tr>)}
            {loading || error || courses.length === 0 ? <tr><td colSpan={courseColumns.length} className="px-5 py-16 text-center">
              {loading ? <p role="status">Đang tải danh sách khóa học...</p>
                : error ? <div role="alert"><p className="mb-4 text-red-700">{error}</p><Button type="button" variant="secondary" onClick={() => changeQuery({})}>Thử lại</Button></div>
                  : noResults ? <><p className="font-semibold">Không tìm thấy khóa học phù hợp.</p><p className="mt-2 text-pororo-ink/70">Thử tìm kiếm hoặc chọn trạng thái khác.</p></>
                    : <><p className="font-semibold">Chưa có khóa học nào.</p><p className="mt-2 text-pororo-ink/70">Chọn “Thêm khóa học” để bắt đầu.</p></>}
            </td></tr> : null}
          
      </DataTable>
      <Pagination page={currentPage} pageSize={query.limit} total={total} itemCount={courses.length} loading={loading} disabled={loading || Boolean(error)} ariaLabel="Phân trang khóa học"
        onPageChange={(page) => changeQuery({ offset: (page - 1) * query.limit })}
        onPageSizeChange={(limit) => changeQuery({ limit, offset: 0 })} />
    </section>
    {menu && <RowMenu course={menu.course} anchor={menu.anchor} onClose={closeMenu} onSelect={(kind) => { void openCourse(kind, menu.course.id); }} />}
    {modal && (modal.loading || modal.error) ? <Modal title={modal.kind === "details" ? "Chi tiết khóa học" : modal.kind === "delete" ? "Xóa khóa học?" : "Chỉnh sửa khóa học"} onClose={closeModal} footer={<Button type="button" variant="secondary" onClick={closeModal}>Đóng</Button>}>
      {modal.loading ? <p role="status">Đang tải thông tin khóa học...</p> : <div role="alert"><p className="mb-4 text-sm text-red-700">{modal.error}</p><Button type="button" variant="secondary" onClick={() => { void openCourse(modal.kind, modal.id!); }}>Thử lại</Button></div>}
    </Modal> : <>
      {modal?.kind === "form" && <CourseFormModal token={token} course={modal.course} onClose={closeModal} onSubmit={save} />}
      {modal?.kind === "details" && modal.course && <DetailModal course={modal.course} onClose={closeModal} />}
      {modal?.kind === "delete" && modal.course && <DeleteModal token={token} course={modal.course} onClose={closeModal} onDelete={remove} />}
    </>}
    {toast && <div role="status" className="pointer-events-none fixed bottom-5 right-5 z-[70] max-w-[calc(100vw-2.5rem)] rounded-xl border border-pororo-border bg-white px-5 py-3 text-sm font-semibold text-pororo-ink shadow-lg">{toast}</div>}
  </section>;
}
