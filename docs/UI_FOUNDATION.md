# Pororo English — UI Foundation

## 1. Nguồn chuẩn và phạm vi

UI Foundation được tách từ giao diện Quản lý khóa học Admin đã duyệt (đặc tả ở mục 7.1). Đây là chuẩn hóa component, không phải thiết kế mới.

**Khi phát triển màn hình mới, phải tuân thủ UI Foundation. Nếu thiết kế chưa có trong tài liệu, cần đề xuất để người dùng duyệt trước khi triển khai.**

Component nằm trong `frontend/src/components/ui/`. Hiện đã áp dụng cho ba màn Admin chính thức Khóa học, Lớp học, Phòng học (mục 7) và các màn lịch tuần, học bù, Đổi phòng/Lịch sử dùng chung Admin/Consultant (cập nhật 01/12/2026, mục 8). Các màn khác (Phân công giáo viên, Ghi danh, Kết quả học tập, Teacher, Student) vẫn dùng giao diện cũ. Không tự chuyển đổi hàng loạt các màn hình hay vai trò khác.

Tài liệu này đã gộp ba đặc tả gốc `ADMIN_COURSE_UI_SPEC.md`, `ADMIN_CLASS_UI_SPEC.md`, `ADMIN_ROOM_UI_SPEC.md` (lưu trữ ngoài project ngày 29/11/2026, xem [DEMO_GUIDE.md](DEMO_GUIDE.md) mục Lưu trữ). Mục 7 là nguồn chuẩn cho ba màn hình đó.

## 2. Bảng màu và token

Nguồn duy nhất cho màu thương hiệu là `@theme` trong `frontend/src/app/globals.css`. Sử dụng utility Tailwind từ token, không khai báo lại mã màu trong từng màn hình.

| Vai trò | Màu | Token | Utility ví dụ |
| --- | --- | --- | --- |
| Sidebar | `#A7D4DD` | `--color-pororo-sidebar` | `bg-pororo-sidebar` |
| Primary / menu active | `#087F90` | `--color-pororo-active` | `bg-pororo-active` |
| Chữ và icon chính | `#064B60` | `--color-pororo-ink` | `text-pororo-ink` |
| Hover / Polar Blue | `#D9F1F4` | `--color-pororo-hover` | `hover:bg-pororo-hover` |
| Nền nội dung | `#F1FAFB` | `--color-pororo-content` | `bg-pororo-content` |
| Header / đầu bảng | `#EAF8FA` | `--color-pororo-header` | `bg-pororo-header` |
| Card | `#FFFFFF` | `--color-pororo-card` | `bg-pororo-card` |
| Viền / đường phân cách | `#C7E5EA` | `--color-pororo-border` | `border-pororo-border` |
| Điểm nhấn nhỏ | `#FFBF24` | `--color-pororo-accent` | `bg-pororo-accent` |

Menu active dùng chữ/icon trắng. Vàng dành cho dấu nhấn nhỏ, không làm nền Sidebar hay nút primary. Trạng thái nguy hiểm/lỗi giữ các utility đỏ đã có trong mẫu duyệt (`red-700`, `red-800`, `red-50`, `red-200`), không tự thêm một bảng màu trạng thái mới.

## 3. Typography, spacing và layout

- Kế thừa font hiện tại của ứng dụng; không tự thay font trong component.
- Tiêu đề màn hình: `text-2xl sm:text-[28px] font-extrabold`; mô tả phụ `text-sm`, màu ink với opacity hiện có.
- Tiêu đề modal: `text-xl font-extrabold`. Bảng, input, nút và nội dung modal: `text-sm` (14px). Nhãn trường `font-semibold`; tên khóa học `font-semibold`; đầu bảng `font-bold`.
- Dòng phụ chương trình, thông báo lỗi tại trường và bộ đếm: `text-xs` (12px).
- Khoảng cách chính: 8 / 12 / 16 / 20 / 24 / 32px, dùng utility Tailwind hiện có. Form cách các trường 16px, label cách control 8px.
- Bo góc: control/nút 8px (`rounded-lg`), menu 12px (`rounded-xl`), card/modal 16px (`rounded-2xl`). Không tạo token radius trùng với các utility có sẵn.
- Một hàng tiêu đề chứa tên/mô tả bên trái, nút Thêm bên phải. Một card trắng bên dưới chứa toolbar, bảng và phân trang; không đặt form nhập trực tiếp trên trang.
- Card viền 1px, `border-pororo-border`. Không thêm KPI, biểu đồ, gradient hay hiệu ứng 3D.

### Sidebar và Header

- Tiếp tục dùng `components/layout/admin-sidebar.tsx` và `admin-header.tsx`; không tạo layout riêng cho từng vai trò.
- Sidebar đồng màu `#A7D4DD` từ logo đến tài khoản; chữ/icon Deep Teal. Active nền primary/chữ trắng, hover Polar Blue, divider theo token border.
- Giữ menu, icon, nhãn chức năng, Accordion một nhóm mở, vị trí tài khoản và Đăng xuất.
- Desktop Sidebar 276px, thu gọn 88px. Mobile drawer rộng `min(86vw, 300px)`; chuyển chế độ tại `lg` (1024px).
- Logo duy nhất: `/images/pororo_english_logo.png`, trong suốt, nguyên màu và đúng tỷ lệ. Không khung trắng, CSS filter, dựng lại bằng icon/chữ hoặc cắt ảnh. Giữ cách co logo đang có khi thu gọn.
- Header nền `#EAF8FA`, chữ/icon Deep Teal; cao 76px trên mobile, 84px từ `lg`. Giữ breadcrumb, tiêu đề, avatar và Đăng xuất.
- Nội dung giữ padding hiện tại: 16px, từ `sm` là 24px, từ `lg` là 32px. UI Foundation không tự đổi chiều rộng hoặc bố cục Dashboard.

## 4. Component được chuẩn hóa

### Button — `button.tsx`

- `variant="primary"` mặc định: primary, chữ trắng; hover Deep Teal.
- `variant="secondary"`: trắng, viền border, chữ kế thừa; hover Polar Blue.
- `variant="danger"`: đỏ, chữ trắng, dùng cho Xóa/Bỏ thay đổi.
- Giữ padding `px-4 py-2.5`, chữ 14px, bo 8px. Chiều cao theo mẫu hiện tại: primary/danger khoảng 40px; secondary khoảng 42px do có viền. Không tự ép về kích thước khác.
- Mặc định `type="button"`; nút gửi form phải chỉ rõ `type="submit"`. Giữ disabled, chống gửi trùng trong logic màn hình và focus ring rõ.

### Input / Textarea / Select — `form-controls.tsx`

- Component nhận các native React props; giữ nguyên kiểu dữ liệu, validation và event của màn hình.
- Nền trắng, chữ Deep Teal, viền border, bo 8px, padding `px-3 py-2.5`; cao control một dòng khoảng 42px.
- Focus dùng ring primary/25. Giữ các utility `!` ở viền/chữ để tương thích CSS form toàn cục hiện hữu, không sửa global selector ảnh hưởng màn hình khác.
- Select trong toolbar/phân trang dùng `className="w-auto!"`; input tìm kiếm có `pl-11` cho icon.
- Textarea mặc định 4 dòng, cho phép resize dọc và giữ xuống dòng. Không gắn mặc định `maxLength` có thể âm thầm chặn nội dung; validation thuộc nghiệp vụ.

### FormField — `form-field.tsx`

- `id` phải trùng với `id` control. Label rõ; dấu `*` cho trường bắt buộc.
- Lỗi đặt ngay dưới trường, `role="alert"`, id `${id}-error`. Caller truyền `aria-invalid` và `aria-describedby` cho control.
- Không tự bọc thêm input hoặc thay đổi payload. Form khóa học vẫn quản lý required, giới hạn số, mô tả và lỗi API.

### DataTable — `data-table.tsx`

- Wrapper cuộn ngang; bảng rộng 100%, tối thiểu 700px, không ép cột trên mobile.
- Caption ẩn thị giác nhưng có cho trình đọc màn hình. `columns` chỉ mô tả header và căn chỉnh; hàng dữ liệu truyền bằng `children` với HTML `tr`/`td` thông thường.
- Đầu bảng nền header; header `px-5 py-4 font-bold`. Các lớp ô/hàng có sẵn trong `tableStyles` ở `styles.ts`.
- Hàng viền border, xen nền nội dung/50 và hover Polar Blue/40. Ô thường `px-5 py-4`; ô thao tác `px-5 py-3`; số căn giữa và `tabular-nums`.
- Khóa học có 6 cột theo bổ sung đã duyệt: STT / Tên khóa học / Số buổi / Điểm đạt / Trạng thái / Thao tác. Chương trình là dòng phụ dưới tên; mô tả không vào bảng. Riêng bảng này dùng `lg:py-2.5` và khoảng cách dòng phụ `lg:mt-0.5` để gọn hơn trên desktop; không đổi kích thước nút ba chấm hoặc các bảng khác.
- Loading/empty/error dùng hàng `colSpan` đúng số cột. Component không tự tải, lọc hay sắp xếp dữ liệu.

### Pagination — `pagination.tsx`

- Điều khiển bằng `page`, `pageSize`, `total`, `itemCount`, callback đổi trang và số dòng. Các lựa chọn đã duyệt: 10 / 20 / 50.
- Hiển thị `Hiển thị x–y / tổng số`, trang đang chọn và nút Trước/Sau. Màn hình chính giữ tối đa 5 số trang; prop `pages` bảo toàn cách hiển thị sẵn có của Preview.
- Caller tiếp tục reset trang khi tìm kiếm/lọc/đổi số dòng, xử lý trang cuối rỗng sau xóa và phân trang từ Backend. Component chỉ hiển thị, không đổi nghiệp vụ query.
- Không sắp xếp dữ liệu của riêng một trang như thể toàn bộ danh sách. Course/Class/Room API dùng `sort_by`/`sort_order` trước phân trang; Course hỗ trợ `created_at`/`name`, `asc`/`desc`, mặc định mới nhất và ID làm tiêu chí phụ. Đổi sắp xếp đặt lại trang đầu, giữ tìm kiếm và trạng thái.

### ActionMenu — `action-menu.tsx`

- `ActionMenuTrigger` giữ nút `⋯` 36×36px, có `aria-label`, `aria-haspopup`, `aria-expanded` và `aria-controls` do caller truyền.
- `ActionMenu` nhận anchor, id, ariaLabel, danh sách action và callback đóng. Mẫu hiện tại rộng 200px, bo 12px, padding 6px; item `px-3 py-2.5`.
- Dùng portal/fixed để không bị card hoặc bảng cắt; giữ vị trí tránh mép viewport theo mẫu ba thao tác đã duyệt.
- Đóng khi chọn, click ngoài, Esc, scroll hoặc resize. Hỗ trợ ArrowUp/ArrowDown, Home/End, Tab và trả focus về trigger.
- Thao tác nguy hiểm dùng chữ đỏ. Caller chỉ truyền action đã được quyền/API cho phép; component không tự suy đoán quyền hoặc gọi API.

### Modal / ConfirmDialog — `modal.tsx`

- Giữ native `dialog.showModal()`, căn giữa, tối đa 640px; mobile chừa 16px mỗi cạnh. Không đổi sang drawer.
- Bo 16px, nền trắng, viền border, overlay hiện có. Nội dung tối đa `100dvh - 32px`; body cuộn riêng, header/footer luôn tiếp cận được.
- Header/footer padding ngang 20px, từ `sm` là 24px; body padding dọc 20px. Footer nút canh phải, cách nhau 12px.
- Có tiêu đề được liên kết aria, nút X, Esc, backdrop click và vòng Tab giữ focus trong modal. `busy` chặn đóng và nút khi đang xử lý.
- `ConfirmDialog` dùng cùng Modal, nút secondary và danger, label cụ thể do caller cung cấp. Logic xác nhận bỏ thay đổi, submit bất đồng bộ, chống gửi trùng và lỗi server vẫn nằm trong màn hình.
- Theo đặc tả Lớp học đã duyệt: `size="compact"` rộng tối đa 480px; `confirmVariant="primary"` dùng cho khai giảng/hoàn thành/lưu chỉ tiêu, `confirmDisabled` thể hiện điều kiện chưa đạt. Mặc định cũ vẫn là 640px và danger. ActionMenu hỗ trợ số mục theo trạng thái và cuộn khi viewport thấp; giữ kiểu hiển thị, bàn phím và mặc định của Khóa học.
- Thêm/Sửa khóa học giữ nguyên một form dùng chung; input tên/chương trình toàn hàng, các trường số thành 2 cột từ `sm`, trạng thái rồi textarea mô tả ở cuối.

### Badge trạng thái — các danh sách Admin đã duyệt

Danh sách khóa học đã được duyệt bổ sung badge theo ảnh tham chiếu: pill nhỏ `rounded-full px-3 py-1 text-xs font-semibold`, chấm trang trí ẩn với trình đọc màn hình; Hoạt động dùng `green-100/green-800`, chấm `green-600`; Ngừng hoạt động dùng `slate-100/slate-600`, chấm `slate-500`. Luôn có nhãn chữ theo `Course.status`, không chỉ phân biệt bằng màu. Đây là mẫu riêng của bảng khóa học; chưa tạo abstraction StatusBadge hoặc áp dụng cho các màn khác, không đổi cách hiển thị trong modal.

Danh sách lớp học cũng đã được duyệt dùng pill nhỏ, không có chấm: Chờ mở `amber-100/amber-800`, Đang học `green-100/green-800`, Đã kết thúc `slate-100/slate-600`. Lấy nhãn theo trạng thái Backend; không đổi modal hoặc tự áp dụng vào các màn khác. Các bổ sung này mới kiểm tra tĩnh, chưa nghiệm thu giao diện thực tế.

Danh sách phòng học dùng cùng mẫu pill và chấm của danh sách khóa học, lấy từ `Room.status`. Hoạt động/Ngừng hoạt động chỉ nói về trạng thái hoạt động, không biểu thị phòng trống hay đang sử dụng. Không đổi cách hiển thị trong modal hoặc bổ sung thanh sức chứa. Bổ sung này mới kiểm tra tĩnh, chưa kiểm thử giao diện/API thực tế.

## 5. Ví dụ sử dụng

Các ví dụ dưới đây dành cho component phía client nếu có state/event.

```tsx
import { Button } from "@/components/ui/button";
import { Input, Textarea, Select } from "@/components/ui/form-controls";
import { FormField } from "@/components/ui/form-field";

<FormField id="name" label="Tên khóa học" required error={errors.name}>
  <Input id="name" required value={name} onChange={(e) => setName(e.target.value)}
    aria-invalid={Boolean(errors.name)} aria-describedby={errors.name ? "name-error" : undefined} />
</FormField>
<Textarea id="description" rows={4} value={description} onChange={(e) => setDescription(e.target.value)} />
<Select value={status} onChange={(e) => setStatus(e.target.value)}>
  <option value="active">Hoạt động</option>
  <option value="inactive">Ngừng hoạt động</option>
</Select>
<Button type="submit" disabled={saving}>Lưu</Button>
<Button variant="secondary" onClick={cancel}>Hủy</Button>
```

```tsx
import { DataTable } from "@/components/ui/data-table";
import { tableStyles } from "@/components/ui/styles";
import { Pagination } from "@/components/ui/pagination";

<DataTable caption="Danh sách khóa học" columns={columns}>
  {items.map((item) => <tr key={item.id} className={tableStyles.row}>
    {/* Render đúng các ô đã được duyệt, dùng tableStyles.cell/numberCell/actionCell. */}
  </tr>)}
</DataTable>
<Pagination page={page} pageSize={pageSize} total={total} itemCount={items.length}
  loading={loading} disabled={loading || Boolean(error)} ariaLabel="Phân trang khóa học"
  onPageChange={setPage} onPageSizeChange={changePageSize} />
```

```tsx
import { Modal, ConfirmDialog } from "@/components/ui/modal";
import { ActionMenu, ActionMenuTrigger } from "@/components/ui/action-menu";

<ActionMenuTrigger aria-label="Thao tác khóa học" aria-expanded={Boolean(anchor)}
  aria-controls={anchor ? "course-actions" : undefined} onClick={(e) => setAnchor(e.currentTarget)} />
{anchor && <ActionMenu id="course-actions" ariaLabel="Thao tác khóa học" anchor={anchor} onClose={closeMenu}
  items={[
    { id: "view", label: "Xem chi tiết", onSelect: view },
    { id: "edit", label: "Chỉnh sửa", onSelect: edit },
    { id: "delete", label: "Xóa khóa học", danger: true, onSelect: askDelete },
  ]} />}
{viewing && <Modal title="Chi tiết khóa học" onClose={close} footer={<Button variant="secondary" onClick={close}>Đóng</Button>}>
  {/* Nội dung chỉ đọc từ API. */}
</Modal>}
{deleting && <ConfirmDialog title="Xóa khóa học?" busy={saving} onClose={cancel}
  confirmLabel={saving ? "Đang xóa..." : "Xóa khóa học"} onConfirm={remove}>
  <p>Bạn có muốn xóa khóa học này khỏi danh sách?</p>
</ConfirmDialog>}
```

## 6. Những điều AI không được tự ý thay đổi

1. Không thay bảng màu, font, spacing, radius, cấu trúc Sidebar/Header hoặc logo đã duyệt; không thêm gradient, 3D hay thành phần mới.
2. Không thêm biến thể component hoặc StatusBadge khi chưa có mẫu duyệt. Đề xuất trước nếu yêu cầu mới nằm ngoài tài liệu.
3. Không thêm/bớt cột, bộ lọc, trường dữ liệu, action hoặc thay modal bằng drawer ngoài quyết định của người dùng.
4. Không đưa dữ liệu mẫu từ Preview vào màn hình chính. Không giả lập API thành công hoặc tự mở quyền trên Frontend.
5. Không đổi validation, payload, phân quyền, xóa mềm, snapshot, công thức điểm hoặc quy tắc nghiệp vụ trong component UI.
6. Không đổi toàn bộ global CSS để sửa một màn hình; không áp dụng đại trà foundation cho các màn hình khác nếu chưa được giao.
7. Không thêm UI library lớn hoặc abstraction phức tạp cho các mẫu hiện tại.
8. Thay đổi component chung phải kiểm tra caller bị ảnh hưởng, TypeScript, ESLint, production build, hành vi và ảnh desktop/mobile trước/sau. Nếu chưa xác minh được, phải ghi rõ giới hạn.

Toast và các form nghiệp vụ vẫn thuộc màn hình hiện tại; chưa tách thêm component ngoài các mẫu được yêu cầu. Các component UI không chứa Course API, JWT/RBAC, dữ liệu mẫu hoặc logic database.

## 7. Màn hình Admin đã duyệt

Ba màn hình dưới đây đã được người dùng duyệt và chạy chính thức với API thật, điều hướng qua `/?view=courses`, `/?view=classes`, `/?view=rooms`. Source: `course-manager.tsx` + `course-ui.tsx`, `class-manager.tsx` + `class-ui.tsx` + `class-action-modals.tsx`, `room-manager.tsx` + `room-ui.tsx` trong `frontend/src/features/admin/`. Preview của ba màn đã gỡ khỏi source sau khi duyệt. **Không thay đổi bố cục, cột, thao tác, trường, trạng thái hoặc câu chữ đã duyệt khi chưa được duyệt lại.**

Quy định chung: dùng đúng token mục 2, Sidebar/Header/logo mục 3 và các component mục 4. Next.js Dev Indicator (biểu tượng N) được ẩn bằng `devIndicators: false` trong `next.config.ts`; không xóa avatar, tài khoản hoặc Đăng xuất. Mỗi màn có hàng tiêu đề (tên + mô tả bên trái, nút Thêm primary bên phải) và một card trắng chứa toolbar, bảng, phân trang. Modal Thêm/Sửa/Chi tiết rộng tối đa khoảng 640px; Modal xác nhận khoảng 440–480px (`size="compact"`). Phân trang 10/20/50 dòng.

### 7.1. Quản lý khóa học

**Danh sách (phương án A)**

- Tiêu đề **Quản lý khóa học** kèm mô tả phụ ngắn; nút `+ Thêm khóa học`.
- Toolbar: ô tìm kiếm theo tên/chương trình, bộ lọc trạng thái và sắp xếp cùng hàng khi đủ chỗ, tự xuống hàng khi hẹp. Sắp xếp toàn bộ kết quả qua API: Mới nhất (mặc định), Cũ nhất, Tên A–Z, Tên Z–A; không sắp xếp riêng trang hiện tại. Không thêm bộ lọc ngoài yêu cầu.
- Bảng **6 cột** theo bổ sung đã duyệt: `STT` | `Tên khóa học` | `Số buổi` | `Điểm đạt` | `Trạng thái` | `Thao tác`.
  - STT = `(trang - 1) × số dòng/trang + thứ tự trong trang`.
  - Tên căn trái, nổi bật vừa phải; `program` là dòng phụ nhỏ dưới tên, không tạo cột mới.
  - Số buổi và điểm đạt căn giữa; điểm đạt theo thang 0–10 của Backend, không dùng ví dụ 60/65/70.
  - Cột Thao tác chỉ có nút `⋯`. Không hiển thị `description` trong bảng.
  - Header xanh nhạt, hàng trắng/xen nhẹ; màn hình hẹp cuộn ngang thay vì ép cột.
- Phân trang mặc định 10 dòng, chọn 10/20/50; hiển thị `Hiển thị x–y / tổng số`, trang đang chọn, nút Trước/Sau. Tìm kiếm hoặc đổi số dòng thì đặt lại trang phù hợp.

**Menu ba chấm:** `Xem chi tiết` mở Modal chi tiết; `Chỉnh sửa` mở Modal form dùng chung với Thêm; `Xóa khóa học` mở Modal xác nhận riêng kiểu nguy hiểm. Đóng khi chọn thao tác, nhấn ra ngoài hoặc `Esc`; không bị card/bảng cắt; có bàn phím và aria-label. Chỉ hiện thao tác API/quyền cho phép, không giả lập thành công.

**Modal Thêm / Chỉnh sửa:** Modal giữa màn hình, khoảng 640px trên desktop, responsive; nội dung cuộn được, footer Hủy/Lưu luôn tiếp cận được. Một form cho cả tạo và sửa; khi sửa điền sẵn dữ liệu API. Thứ tự trường và giới hạn theo schema hiện hành:

1. `name` — **Tên khóa học**, toàn hàng, bắt buộc, tối đa 150 ký tự.
2. `program` — **Chương trình**, toàn hàng, bắt buộc, tối đa 100 ký tự.
3. `duration_months` — **Thời lượng (tháng)**, 1–120; `total_sessions` — **Tổng số buổi**, số nguyên dương. Mỗi trường nửa hàng.
4. `standard_tuition` — **Học phí (VND)**, ≥ 0; `passing_score` — **Điểm chuẩn đầu ra (0–10)**. Mỗi trường nửa hàng.
5. `status` — **Trạng thái**, chỉ các giá trị API hỗ trợ.
6. `description` — **Mô tả khóa học (Không bắt buộc)**, textarea toàn hàng ở cuối form, 4 dòng ban đầu.

Có lỗi tại trường, trạng thái đang lưu và chống gửi trùng; đóng form có thay đổi chưa lưu phải xác nhận bỏ thay đổi. Sửa Course không được làm thay đổi snapshot số buổi/điểm của lớp đã có.

**Mô tả khóa học (`description`)**, đã triển khai qua migration `c04e9a3b7d82`:

- Văn bản thuần, cột `TEXT NULL`, không bắt buộc, tối đa **1.000 ký tự**, cho phép xuống dòng. Không rich text, HTML, ảnh hoặc Markdown rendering; hiển thị an toàn và giữ xuống dòng.
- Textarea có bộ đếm `n/1000`, không âm thầm cắt chuỗi; vượt 1.000 ký tự thì từ chối lưu và báo lỗi tại trường.
- Để trống lưu `null`; khi xem hiển thị **"Chưa có mô tả"**. Admin thêm/sửa/xóa mô tả được sau khi tạo khóa học. Không triển khai LMS trong phạm vi này.

**Modal Xem chi tiết:** Modal giữa màn hình (không drawer), chỉ đọc; hiển thị tên, chương trình, thời lượng, học phí, tổng số buổi, điểm đạt, trạng thái và mô tả đầy đủ; ID/ngày tạo/ngày cập nhật nếu API cung cấp, không tạo dữ liệu giả. Đóng bằng nút Đóng, `X`, `Esc`.

**Modal Xóa:** xác nhận riêng, nêu rõ tên khóa học, nút `Hủy` và `Xóa khóa học` phân biệt rõ. Tuân thủ xóa mềm và ràng buộc liên kết lớp; API từ chối thì hiển thị lý do, không tự xóa dữ liệu liên quan.

**Trạng thái:** loading, danh sách rỗng, không có kết quả tìm kiếm, lỗi API, thành công (toast ngắn), đang lưu/xóa. Lỗi validation sát trường, lỗi server dễ hiểu; tương thích desktop/mobile, focus rõ, nhãn input, điều hướng bàn phím, tương phản tốt. Không hardcode dữ liệu trong màn chính.

**Tiêu chí đã nghiệm thu ban đầu:** 5 cột; nút Thêm ở hàng tiêu đề; `⋯` có 3 chức năng; Xem và Thêm/Sửa là Modal giữa; `description` tối đa 1.000 ký tự được lưu/trả về và không hiển thị trong bảng; nghiệp vụ Course được giữ nguyên. **Bổ sung hiện tại, chưa kiểm thử thực tế:** 6 cột có badge trạng thái, sắp xếp phía server và hàng gọn hơn trên desktop theo yêu cầu mới; chỉ kiểm tra tĩnh trong đợt triển khai này. Ngoài phạm vi: sửa thiết kế vai trò khác, đổi điều hướng, LMS, thêm trường chưa duyệt, đổi kết quả/xếp lịch/lớp học, refactor lớn.

### 7.2. Quản lý lớp học

**Danh sách**

- Tiêu đề **Quản lý lớp học**, mô tả "Theo dõi và quản lý các lớp học tại trung tâm."; nút `+ Thêm lớp học`.
- Toolbar chỉ có 4 ô: tìm tên lớp (`q`), lọc khóa học (`course_id`), lọc trạng thái, Sắp xếp theo. Sắp xếp chỉ có Ngày tạo (`created_at desc`, mặc định) và Tên lớp (`name asc`), dùng API trước phân trang. Không có ô Thứ tự hoặc lựa chọn sắp xếp trạng thái trên UI. Mọi thay đổi tìm kiếm/lọc/sắp xếp về trang đầu và giữ điều kiện khác. Bố cục một cột khi hẹp, 2 cột từ `sm`, 4 cột từ `xl`; tìm kiếm và các Select căn theo đáy control.
- Bảng đúng **7 cột**:

| STT | Cột | Cách hiển thị |
|---|---|---|
| 1 | STT | `offset + thứ tự trong trang`, liên tục qua các trang |
| 2 | Tên lớp | Tên nổi bật, lịch/ca ở dòng phụ, ví dụ "Thứ 2, 4, 6 · 18:00–19:45" |
| 3 | Khóa học | Tên khóa học liên kết |
| 4 | Sĩ số | Dòng chính đậm `active_students/max_students`; giữa là thanh độ đầy 64×6px; dòng phụ "Tối thiểu {min_students}" |
| 5 | Số buổi | `total_sessions_snapshot` hoặc "Chưa chốt" |
| 6 | Trạng thái | Badge Chờ mở / Đang học / Đã kết thúc theo mẫu đã duyệt |
| 7 | Thao tác | Menu ba chấm |

Không thêm cột lịch học riêng. API danh sách lớp trả thêm `active_students` chỉ đọc: đếm Enrollment `status='active'`, gom nhóm theo các ID lớp trên trang bằng một truy vấn tổng hợp, không đếm yêu cầu đăng ký hoặc ghi danh đã hủy, không N+1. Không thêm trường vào schema database hoặc thay API tạo/sửa/chi tiết. Không hiển thị giáo viên hay tiến độ khi chưa có API. Bảng cuộn ngang khi hẹp; số dòng 10/20/50, chỉ tiêu chưa có vẫn là "Chưa chốt". Giảm padding hàng riêng màn này bằng `lg:py-2.5`, khoảng cách dòng phụ `lg:mt-0.5`, căn giữa dọc các ô; giữ zebra/hover và nút ba chấm 36px.

Thanh độ đầy chỉ là UI, tính `active_students/max_students × 100`, chặn độ rộng trong 0–100%. Track `pororo-border/50`, fill `pororo-accent` khi chưa đạt `min_students`, `pororo-active` khi đã đạt; bo tròn, không in phần trăm hay thêm tooltip. Dữ liệu thiếu/không hợp lệ hoặc `max_students <= 0`: không chia, phần chưa biết hiển thị "—", không tô mức đầy giả; nếu chỉ thiếu tối thiểu thì giữ độ rộng thực và dùng fill trung tính. Progress có nhãn lớp, giá trị và mô tả đọc được; không thêm focus bàn phím. Riêng ô Sĩ số dùng `lg:py-2` để hạn chế tăng chiều cao hàng; badge trạng thái giữ nguyên.

**Modal Thêm lớp học** (bố cục như Modal Thêm khóa học):

| Trường | Bố cục | Validation |
|---|---|---|
| Tên lớp | Toàn hàng | Bắt buộc, 1–150 ký tự sau trim |
| Khóa học | Toàn hàng | Bắt buộc, Course active |
| Sĩ số tối thiểu | Nửa hàng | Số nguyên dương |
| Sĩ số tối đa | Nửa hàng | Số nguyên, ≥ sĩ số tối thiểu |
| Lịch học cố định | Nửa hàng | Bắt buộc chọn 246 hoặc 357 |
| Ca học cố định | Nửa hàng | Bắt buộc chọn một trong hai ca |
| Ngày bắt đầu dự kiến | Nửa hàng | Tùy chọn |
| Ngày kết thúc dự kiến | Nửa hàng | Tùy chọn |
| Trạng thái | Toàn hàng | Chờ mở, chỉ đọc |

- Hai ngày dự kiến cùng có hoặc cùng để trống; ngày bắt đầu không sau ngày kết thúc.
- `246` = Thứ 2, 4, 6; `357` = Thứ 3, 5, 7; `evening_1` = 18:00–19:45; `evening_2` = 20:00–21:45. Không tự chọn sẵn lịch hoặc ca khi Admin chưa nhập.
- Khung **Lịch học đã chọn** ngay dưới Lịch học và Ca học, cập nhật theo lựa chọn (ví dụ "Thứ 2, 4, 6 · 18:00–19:45"); chưa chọn đủ thì hiển thị hướng dẫn. Đây không phải trường dữ liệu.
- Footer: Hủy / Thêm lớp học. Không đưa phòng học hoặc giáo viên vào form.

**Modal Chỉnh sửa lớp học** (cùng bố cục, tiêu đề "Chỉnh sửa lớp học"):

- **Chờ mở (`pending`):** sửa tên, sĩ số, lịch 246/357 và ca nếu không vi phạm ràng buộc, ngày dự kiến.
- **Đang học (`ongoing`):** khóa khóa học, lịch và ca; cho sửa tên; sĩ số và ngày dự kiến theo ràng buộc hiện có. Phòng ưu tiên không chặn thay đổi sĩ số tối đa; khi tăng sĩ số, Backend kiểm tra sức chứa phòng thực tế của các buổi đã xếp. Khi có buổi đã xếp, Backend cho đổi ngày nếu các buổi chính khóa còn nằm trong khoảng mới, nhưng không cho xóa ngày đã thiết lập.
- **Đã kết thúc (`completed`):** không mở form, chỉ xem chi tiết.
- Trạng thái trong form là chỉ đọc; không chuyển trạng thái bằng nút Lưu thay đổi. Footer: Hủy / Lưu thay đổi; cảnh báo khi đóng form có thay đổi chưa lưu, chống gửi trùng, lỗi theo trường.
- **Triển khai hiện tại:** trường Khóa học bị khóa ở mọi trạng thái khi sửa (`courseLocked = Boolean(item)` trong `class-ui.tsx`), chặt hơn đặc tả gốc vốn cho lớp Chờ mở đổi khóa "nếu đủ điều kiện". Mở lại cần được duyệt cùng quy tắc Backend về dữ liệu phụ thuộc.

**Modal Chi tiết lớp học:** chỉ đọc, footer chỉ có nút Đóng, bốn nhóm:

1. Thông tin lớp học: tên lớp, khóa học, trạng thái, giới hạn sĩ số, chỉ tiêu số buổi.
2. Lịch học cố định, trong khung nền `#EAF8FA`: nhóm thứ 246/357, ca và khung giờ, ngày bắt đầu/kết thúc dự kiến; ghi chú "Phòng được phân bổ riêng từng buổi; buổi học bù có thể ngoại lệ về ngày hoặc ca theo quy trình".
3. Thông tin hoàn thành, chỉ khi lớp đã kết thúc và có dữ liệu: thời điểm hoàn thành, người thực hiện. Không tự suy đoán tên người dùng nếu API chỉ trả ID.
4. Thông tin quản lý: ngày tạo, ngày cập nhật cuối.

Trường không có dữ liệu hiển thị "Chưa cập nhật" hoặc "Chưa chốt" tùy ngữ cảnh. Không hiển thị điểm chuẩn snapshot, giáo viên hoặc sĩ số thực tế trong Modal khi API chi tiết chưa trả; `active_students` hiện chỉ có ở API danh sách.

**Menu ba chấm** (`ActionMenu`; điều kiện cuối cùng do Backend kiểm tra):

| Thao tác | Chờ mở | Đang học | Đã kết thúc |
|---|---|---|---|
| Xem chi tiết | Có | Có | Có |
| Chỉnh sửa | Có | Có | Không |
| Khai giảng lớp | Có | Không | Không |
| Hoàn thành lớp | Không | Có | Không |
| Bổ sung chỉ tiêu | Nếu chưa có | Nếu chưa có | Không |
| Xóa lớp | Có điều kiện | Không | Không |

Thao tác chuyển trạng thái nằm trong menu, không nằm trong Modal Sửa.

**Modal xác nhận** (`ConfirmDialog` compact):

- **Xác nhận khai giảng lớp:** tên lớp, khóa học, lịch và ca, điều kiện đủ sĩ số tối thiểu và điều kiện có giáo viên phân công hợp lệ. Nút Hủy / Khai giảng lớp. Backend thực thi: số ghi danh active ≥ `min_students` và có phân công active hợp lệ với Teacher active (`check_class_start` trong `classes.py`).
- **Xác nhận hoàn thành lớp:** có chỉ tiêu số buổi; số buổi đã xác nhận bằng đúng chỉ tiêu; không còn buổi đã xếp lịch hoặc buổi hoàn thành chưa xác nhận; điểm danh hợp lệ; không đếm trùng buổi gốc và buổi bù. Không yêu cầu toàn bộ học viên đạt. Nút Hủy / Hoàn thành lớp.
- **Xóa lớp học?:** tên lớp và cảnh báo không thể hoàn tác. Đây là xóa bản ghi, không phải xóa mềm như Course. Backend chỉ cho xóa lớp Chờ mở và từ chối khi lớp đã có phân bổ phòng, phân công giáo viên, ghi danh, yêu cầu đăng ký hoặc buổi học. Nút Hủy / Xóa lớp học, kiểu danger.
- **Bổ sung chỉ tiêu số buổi:** tên lớp, ô số buổi mục tiêu (số nguyên dương), ghi chú chỉ tiêu không được nhỏ hơn số buổi đã chiếm suất. Chỉ hiển thị khi `total_sessions_snapshot` chưa có và lớp chưa hoàn thành. Nút Hủy / Lưu chỉ tiêu.

**Nghiệp vụ lịch đã thống nhất** (tình trạng thực thi xem [ROOM_ALLOCATION_BACKEND_DESIGN.md](ROOM_ALLOCATION_BACKEND_DESIGN.md)): lớp dùng lịch chính khóa cố định 246 hoặc 357 và một ca cố định trong hai ca 18:00–19:45, 20:00–21:45; Consultant phân phòng linh hoạt từng buổi; buổi chính khóa đúng nhóm thứ và ca của lớp; học bù được đổi ngày/ca khi có thỏa thuận và không làm thay đổi lịch chính khóa; Consultant xác nhận lịch học bù sau khi ghi nhận thỏa thuận (chưa có bước riêng trong Backend); khai giảng cần đủ sĩ số tối thiểu và có giáo viên phân công từ trước.

**Tạm hoãn, không tự thêm vào màn hình:** học viên tự hủy đăng ký trước khai giảng; chuyển lớp trong cùng khóa; chuyển sang khóa khác; học phí khi chuyển lớp; giao diện minh chứng, ghi nhận thỏa thuận và phê duyệt học bù chi tiết.

**Tiêu chí đã nghiệm thu:** bảng đúng 7 cột, lịch/ca dưới tên lớp; bộ lọc và bảng nhất quán; form Thêm không tự chọn lịch hoặc ca; khung Lịch học đã chọn cập nhật đúng; form Sửa khóa trường đúng tình huống; Chi tiết chỉ đọc, đúng nhóm, có nút Đóng; menu thay đổi theo trạng thái; Modal xác nhận đúng nội dung và cảnh báo; khớp UI Foundation trên desktop/mobile; không xuất hiện nghiệp vụ tạm hoãn.

### 7.3. Quản lý phòng học

Quản lý phòng học và Phân bổ phòng học là hai chức năng riêng. Room chỉ có một trường `name` dùng chung cho tên/mã phòng, không có mã phòng riêng.

**Danh sách**

- Tiêu đề **Quản lý phòng học**, mô tả "Quản lý danh sách, sức chứa và trạng thái phòng học"; nút `+ Thêm phòng học`.
- Bảng đúng **5 cột**: `STT` | `Tên/mã phòng` | `Sức chứa` (ví dụ "20 học viên") | `Trạng thái` (Hoạt động / Ngừng hoạt động) | `Thao tác` (`⋯`). Không tự bổ sung cột số buổi, phân bổ phòng hoặc tình trạng sử dụng khi Backend không cung cấp.
- Toolbar chỉ có 3 ô: tìm tên/mã phòng (`q`), trạng thái và Sắp xếp theo. Tên phòng gửi `name asc` (mặc định), Sức chứa tăng dần gửi `capacity asc`, Sức chứa giảm dần gửi `capacity desc`; dùng API trước phân trang, không có ô Thứ tự. Đổi tìm kiếm/lọc/sắp xếp về trang đầu và giữ điều kiện khác. Ba ô cùng hàng khi đủ chỗ, tìm kiếm rộng hơn; màn hình vừa tìm kiếm toàn hàng, hai Select ở hàng sau; màn hình nhỏ xếp dọc. Phân trang 10/20/50, **mặc định 20**, giữ STT liên tục và các nút trang hiện có.
- Tên phòng đậm vừa, Deep Teal; sức chứa giữ dạng "15 học viên", không thêm progress. Badge trạng thái theo mẫu Khóa học. Các ô căn giữa dọc, header không xuống dòng không cần thiết; padding riêng bảng phòng dùng `lg:py-2` để gọn hơn trên desktop, giữ nút ba chấm 36px, zebra, hover và cuộn ngang. Không đổi modal, Sidebar/Header, logo, màu thương hiệu hoặc các màn khác.

**Modal Thêm phòng học:** Tên/mã phòng toàn hàng; Sức chứa bên trái, Trạng thái bên phải; footer Hủy / Thêm phòng học. Validation: `name` bắt buộc, chuẩn hóa khoảng trắng, tối đa 100 ký tự, không trùng (không phân biệt hoa/thường, kể cả phòng đã xóa); `capacity` số nguyên 1–2.147.483.647; `status` active/inactive, mặc định active. Không có trường phân bổ phòng, giáo viên, lớp học hoặc ca học.

**Modal Chỉnh sửa phòng học:** cùng bố cục, điền thông tin phòng đang chọn; sửa tên/mã, sức chứa, trạng thái. Quy tắc Backend:

- Không giảm sức chứa thấp hơn `max_students` lớn nhất của các lớp có buổi `scheduled` tại phòng, kể cả buổi đã quá giờ nhưng chưa xử lý.
- Không chuyển sang inactive khi phòng còn buổi `scheduled`, kể cả buổi đã quá giờ nhưng chưa xử lý.
- `RoomAllocation` cũ chỉ còn dữ liệu lịch sử, đã ngừng ghi; không dùng làm gợi ý hoặc điều kiện giữ phòng, giảm sức chứa hay chuyển inactive. Các kiểm tra vận hành dựa trên phòng thực tế của từng `ClassSession`, không đưa cơ chế phòng ưu tiên trở lại.
- Được sửa tên nếu không trùng tên phòng khác, kể cả phòng đã xóa mềm.

API không trả đủ thông tin để đoán trước quyền sửa từng trường: không tự khóa Input/Select theo suy đoán. Khi Backend trả 409 hoặc lỗi validation: giữ Modal mở, giữ dữ liệu đã nhập, hiển thị lý do rõ ràng, không báo lưu thành công. Footer Hủy / Lưu thay đổi; cảnh báo bỏ thay đổi chưa lưu, chống gửi request trùng.

**Modal Chi tiết phòng học:** chỉ đọc, lấy từ API chi tiết phòng, hai nhóm: Thông tin phòng học (tên/mã, sức chứa, trạng thái) và Thông tin quản lý (ngày tạo, cập nhật lần cuối). Không hiển thị lịch sử phân bổ, số buổi học, thiết bị hoặc thông tin Backend chưa trả. Footer chỉ có nút Đóng.

**Menu ba chấm:** Xem chi tiết, Chỉnh sửa, Xóa phòng học, cho cả phòng active và inactive. Không ẩn Xóa chỉ dựa vào trạng thái phòng.

**Modal Xóa phòng học?:** hiển thị tên phòng cụ thể và giải thích đây là xóa mềm: phòng bị ẩn khỏi danh sách, tên đã xóa vẫn được lưu và không dùng lại được.

- Phòng chưa từng có phân bổ, buổi học hoặc lịch sử đổi phòng (kể cả phòng inactive): được xóa mềm.
- Phòng từng có bất kỳ RoomAllocation, ClassSession hoặc lịch sử đổi phòng: không được xóa, kể cả dữ liệu đã hủy hoặc hoàn thành.
- Backend từ chối: giữ Modal mở, hiển thị lý do cụ thể, không thay đổi dữ liệu hiển thị như thể đã xóa. Footer Hủy / Xóa phòng học, nút kiểu danger.

**API:** `GET /admin/rooms` (tìm kiếm, lọc, sắp xếp, phân trang), `GET /admin/rooms/{id}`, `POST /admin/rooms`, `PUT /admin/rooms/{id}` (đủ ba trường), `DELETE /admin/rooms/{id}` (xóa mềm nếu hợp lệ). Backend quyết định cuối cùng về tên trùng, sức chứa, ngừng hoạt động và xóa. Không dùng RoomAllocation để suy ra phòng trống theo ngày/ca; phòng trống lấy từ `GET /scheduling/room-options`.

## 8. Preview còn trong source

| Route | Nội dung | Trạng thái |
| --- | --- | --- |
| `/ui-preview/consultant/room-change` | Đổi phòng và Lịch sử đổi phòng của Consultant; dữ liệu mẫu ở `features/consultant/room-change-preview-data.ts`, giao diện dùng `RoomChangeModal` / `RoomHistoryModal` thật trong `features/scheduling/room-change-modals.tsx` | Đã duyệt; modal đã nối vào màn chính thức Admin/Consultant ngày 01/12/2026, chưa kiểm thử tích hợp. Giữ Preview để tham khảo |

Preview chỉ dùng dữ liệu mẫu, không gọi API và không thay thế màn hình chính thức. Khi tích hợp, màn chính thức phải dùng API thật, không sao chép dữ liệu mẫu (mục 6, quy tắc 4). Phạm vi tích hợp nằm ở [PROJECT_HANDOFF_FOR_CLAUDE.md](PROJECT_HANDOFF_FOR_CLAUDE.md) mục 6.


### 8.1. Tích hợp lịch và phòng theo từng buổi — 01/12/2026

- `WeeklyScheduling` dùng chung Admin Phân bổ phòng học và Consultant Lập lịch tuần. Thiết kế mới theo ảnh đã duyệt gồm 4 vùng: chọn lớp/tuần, thông tin lớp, bảng phân bổ từng buổi, lịch toàn trung tâm thu gọn mặc định. Không có wizard hoặc bảng chuẩn bị lưu riêng. Desktop dùng bảng 5 cột Ngày học / Ca học / Phòng học / Trạng thái / Thao tác; mobile cùng dữ liệu chuyển thành thẻ từng ngày. Không bắt chọn đủ tuần.
- `SessionWeek` dùng chung màn Lịch học Admin và lịch/hủy/bù Consultant, cùng bộ lọc tuần/lớp/ngày và card buổi. Đổi phòng/Lịch sử dùng lại modal đã duyệt. Nút hủy có lý do và checkbox xác nhận thực tế chưa diễn ra theo Backend; thao tác không đủ điều kiện có giải thích.
- Bỏ nhãn/gợi ý/chọn tự động phòng ưu tiên khỏi màn thật và Preview. Không đổi màu, Sidebar/Header/logo, layout Dashboard hoặc các form CRUD đã duyệt. Chọn phòng chưa lưu không giữ chỗ.
- Lỗi 409/422/503 giữ dữ liệu đang nhập; đổi lớp hoặc tuần khi có lựa chọn chưa lưu phải xác nhận bỏ các lựa chọn đó, hoặc ở lại để lưu trước. Đổi phòng chỉ cập nhật buổi đã lưu và tải lại tình trạng phòng, không xóa các lựa chọn mới. Control có label/focus, thông báo có role alert/status; trong modal đang mở không đổi lớp/tuần để tránh mất nội dung.
- Đây là triển khai đặc tả đã duyệt, không phải nghiệm thu giao diện/chức năng. Chỉ kiểm tra tĩnh; người dùng kiểm thử desktop/mobile, quyền và API sau bàn giao.

#### Chi tiết giao diện phân bổ mới

- Không tự chọn lớp. Khi chưa chọn, hiển thị "Chọn lớp học để bắt đầu phân bổ phòng". Tuần mặc định theo giờ Việt Nam UTC+7; có khoảng ngày dd/mm/yyyy, Tuần trước/sau, Tuần này và Input chọn ngày để chuyển nhanh. Mọi ngày/thứ đều tính từ dữ liệu thực tế, không sao chép nội dung ngày trong ảnh tham chiếu.
- Khung thông tin xanh nhạt gồm tên/badge lớp, giáo viên, 246/357, ca, khoảng ngày, ghi danh active/tối đa, tối thiểu, sức chứa phòng cần có và tiến độ toàn khóa từ API (tổng số buổi, đã xác nhận, đã xếp, còn có thể xếp). Giữ cách trừ các lựa chọn chưa lưu khỏi số suất còn có thể chọn; không sửa snapshot hoặc điều kiện khai giảng.
- Tiến độ tuần lấy các ngày 246/357 nằm trong khoảng ngày của lớp làm mẫu số, không cố định 3. Tử số là các ngày đó đã có buổi cùng lớp/ca chưa hủy; mỗi ngày chỉ đếm một lần, không tính draft. Buổi bù ở ngoài ngày/ca chính khóa không tăng tử số; dữ liệu hủy/bù/ngoài khoảng vẫn giữ để xem lịch và lịch sử. Thiếu khoảng ngày thì hiển thị chưa xác định, tuần không có ngày hợp lệ thì không chia cho 0. Thanh tiến độ có nhãn và giá trị cho trình đọc màn hình.
- Phòng dùng Select native, phòng khả dụng trước, kèm tên, số chỗ và "Còn trống" tại đúng ngày/ca theo `room-options`. Phòng không khả dụng vẫn có trong danh sách nhưng disabled, hiển thị lý do API. Không đoán lớp xung đột, không chọn tự động phòng ưu tiên. Sức chứa phòng đã lưu cũng lấy từ dữ liệu phòng trong `room-options`; khi chưa tải được thì báo chưa có dữ liệu, không dùng sĩ số lớp để giả lập sức chứa.
- Badge luôn có chữ: Chưa xếp `slate-100/slate-600`, Chưa lưu `sky-100/sky-800`, Đã xếp lịch `green-100/green-800`, Cần kiểm tra `amber-100/amber-800`, Đã hủy `red-100/red-800`, Đã giảng dạy `purple-100/purple-800`. `confirmed_at` mới chứng minh đã xác nhận; `completed` cũ thiếu xác nhận hoặc buổi quá giờ chưa xác nhận có cảnh báo theo thời gian thực tế. Đây chỉ là trạng thái trình bày, không thêm trạng thái database.
- Đổi phòng và Lịch sử dùng nguyên modal/hook API chung, giữ quyền từng vai trò và `expected_room_id`. Luôn giữ khả năng xem lịch sử của bản ghi hủy/đã giảng dạy. Không đưa hủy buổi hoặc tạo học bù vào màn phân bổ.
- Cuối bảng: "Có N buổi mới cần lưu" bên trái, nút primary "Lưu phân bổ" bên phải. Nút khóa khi chưa chọn lớp/chưa có draft/đang tải hoặc lựa chọn không hợp lệ/đang lưu. Giữ POST tuần nguyên tử, chống gửi trùng, chỉ rõ buổi lỗi và cho đổi/bỏ lựa chọn. Retry 503 khi dữ liệu lại hợp lệ; không tự ghi đè lịch mới của người khác.
- "Lịch toàn trung tâm trong tuần" mặc định thu gọn, hiển thị số bản ghi chưa hủy, khi mở vẫn giữ đủ bản ghi hủy/bù và các thao tác đổi phòng/lịch sử đã có. Đóng/mở chỉ thay đổi hiển thị, không gọi tải lại API.
- Giữ palette, Sidebar/Header/logo/font; không tạo preview, thêm thư viện, đổi Backend/API, DB/migration hoặc QA-03. Bản triển khai mới chỉ kiểm tra TypeScript/ESLint; chưa kiểm thử trình duyệt, API, responsive hoặc accessibility thực tế.
