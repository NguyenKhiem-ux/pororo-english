import { Button } from "./button";
import { Select } from "./form-controls";

export function Pagination({ page, pageSize, total, itemCount, loading = false, disabled = false, pages, ariaLabel = "Phân trang dữ liệu", onPageChange, onPageSizeChange }: {
  page: number; pageSize: number; total: number; itemCount: number;
  loading?: boolean; disabled?: boolean; pages?: readonly number[]; ariaLabel?: string;
  onPageChange: (page: number) => void; onPageSizeChange: (pageSize: number) => void;
}) {
  const pageCount = Math.max(1, Math.ceil(total / pageSize));
  const offset = (page - 1) * pageSize;
  const start = Math.max(1, Math.min(page - 2, pageCount - 4));
  const visiblePages = pages ?? Array.from({ length: Math.min(pageCount, 5) }, (_, index) => start + index);
  return <div className="flex flex-wrap items-center justify-between gap-4 border-t border-pororo-border px-4 py-4 text-sm sm:px-5">
    <div className="flex flex-wrap items-center gap-4"><label className="flex items-center gap-2">Số dòng
      <Select value={pageSize} onChange={(event) => onPageSizeChange(Number(event.target.value))} className="w-auto! py-2">
        {[10, 20, 50].map((value) => <option key={value} value={value}>{value}</option>)}
      </Select>
    </label><span aria-live="polite">Hiển thị {loading || total === 0 ? 0 : offset + 1}–{loading ? 0 : Math.min(offset + itemCount, total)} / {loading ? 0 : total}</span></div>
    <nav aria-label={ariaLabel} className="flex items-center gap-2">
      <Button variant="secondary" disabled={page === 1 || loading || disabled} onClick={() => onPageChange(page - 1)}>Trước</Button>
      {visiblePages.map((number) => <Button key={number} variant={number === page ? "primary" : "secondary"} disabled={disabled} aria-label={`Trang ${number}`} aria-current={number === page ? "page" : undefined} onClick={() => onPageChange(number)} className="min-w-10 px-3">{number}</Button>)}
      <Button variant="secondary" disabled={page >= pageCount || loading || disabled} onClick={() => onPageChange(page + 1)}>Sau</Button>
    </nav>
  </div>;
}
