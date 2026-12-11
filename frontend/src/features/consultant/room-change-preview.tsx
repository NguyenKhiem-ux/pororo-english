"use client";

// Preview only: Consultant room change and room-change history on sample data. No API call is made.
import { useCallback, useRef, useState } from "react";
import AdminHeader from "@/components/layout/admin-header";
import AdminSidebar from "@/components/layout/admin-sidebar";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/form-controls";
import { FormField } from "@/components/ui/form-field";
import { ApiError } from "@/lib/api/admin-api";
import { RoomChangeModal, RoomHistoryModal, type RoomChangeSession, type RoomChangeSlot } from "@/features/scheduling/room-change-modals";
import { addDays, formatDate, sessionStatusLabels, shiftLabels, weekdayLabel, type RoomChange, type RoomChangeBody, type RoomOptions } from "@/features/scheduling/schedule-utils";
import { consultantMenu } from "./consultant-menu";
import {
  PREVIEW_NOW, PREVIEW_WEEK, initialPreviewServer, previewOtherFreeRoom, previewRivalSession, previewRoomName,
  previewRoomOptions, previewStarted, previewUser, type PreviewServer, type PreviewSession,
} from "./room-change-preview-data";

const scenarios = {
  normal: "Bình thường — đổi phòng thành công",
  stale: "409 — phòng của buổi vừa được người khác đổi",
  occupied: "409 — phòng mới vừa có lớp khác sử dụng",
  busy: "503 — cơ sở dữ liệu bận (lần đầu)",
  "history-loading": "Lịch sử — đang tải",
  "history-error": "Lịch sử — lỗi tải dữ liệu (lần đầu)",
} as const;
type Scenario = keyof typeof scenarios;

const isScenario = (value: string | undefined): value is Scenario => Boolean(value && value in scenarios);
const wait = (ms: number) => new Promise<void>((resolve) => window.setTimeout(resolve, ms));

export default function ConsultantRoomChangePreview({ scenario: requested }: { scenario?: string }) {
  const serverRef = useRef<PreviewServer | null>(null);
  const scenarioRef = useRef<Scenario>(isScenario(requested) ? requested : "normal");
  const armedRef = useRef(true);
  const clockRef = useRef(0);
  const [view, setView] = useState<PreviewServer>(() => initialPreviewServer());
  const [scenario, setScenario] = useState<Scenario>(isScenario(requested) ? requested : "normal");
  const [changeId, setChangeId] = useState<string | null>(null);
  const [historyId, setHistoryId] = useState<string | null>(null);
  const [notice, setNotice] = useState("");
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  /** The simulated Backend; the page only sees it after a (re)load, like a real API client. */
  const server = useCallback(() => {
    serverRef.current ??= initialPreviewServer();
    return serverRef.current;
  }, []);
  const refreshView = useCallback(() => setView(structuredClone(server())), [server]);

  const applyChange = useCallback((target: PreviewSession, roomId: string, by: string, reason: string) => {
    const state = server();
    clockRef.current += 1;
    const entry: RoomChange = {
      id: `preview-change-${clockRef.current}`, session_id: target.id,
      old_room_id: target.room_id, old_room_name: target.room_name, new_room_id: roomId, new_room_name: previewRoomName(roomId),
      changed_by: `user-${by}`, changed_by_name: by, changed_at: new Date(PREVIEW_NOW + clockRef.current * 60_000).toISOString(),
      reason, is_exception: false,
    };
    state.history[target.id] = [entry, ...(state.history[target.id] ?? [])];
    target.room_id = roomId;
    target.room_name = previewRoomName(roomId);
  }, [server]);

  const loadOptions = useCallback(async (slot: RoomChangeSlot): Promise<RoomOptions> => {
    await wait(350);
    return previewRoomOptions(server(), slot.id);
  }, [server]);

  const submit = useCallback(async (session: RoomChangeSession, body: RoomChangeBody): Promise<RoomChangeSession> => {
    await wait(500);
    const state = server();
    const target = state.sessions.find((item) => item.id === session.id);
    if (!target) throw new ApiError("Không tìm thấy buổi học", 404, null);
    const armed = armedRef.current;
    if (armed && scenarioRef.current === "stale") {
      armedRef.current = false;
      const other = previewOtherFreeRoom(state, target.id, [target.room_id, body.room_id]);
      if (other) applyChange(target, other, "Lê Văn Nam", "Đổi theo yêu cầu của giáo viên phụ trách.");
      throw new ApiError("Phòng của buổi học vừa được thay đổi; hãy tải lại lịch và thử lại", 409, null);
    }
    if (armed && scenarioRef.current === "occupied") {
      armedRef.current = false;
      const rival = previewRivalSession(target, body.room_id);
      state.sessions.push(rival);
      throw new ApiError(`Phòng ${previewRoomName(body.room_id)} đã được lớp ${rival.class_name} sử dụng vào ngày và ca này`, 409, null);
    }
    if (armed && scenarioRef.current === "busy") {
      armedRef.current = false;
      throw new ApiError("Cơ sở dữ liệu đang bận, vui lòng thử lại", 503, null);
    }
    // Same order as the Backend: eligibility, then expected_room_id, then the target room.
    const options = previewRoomOptions(state, target.id);
    if (!options.slot_valid) throw new ApiError(options.slot_detail ?? "Không thể đổi phòng", 409, null);
    if (body.expected_room_id !== target.room_id) throw new ApiError("Phòng của buổi học vừa được thay đổi; hãy tải lại lịch và thử lại", 409, null);
    if (body.room_id === target.room_id) throw new ApiError("Phòng mới phải khác phòng hiện tại", 422, null);
    const option = options.items.find((item) => item.room_id === body.room_id);
    if (!option?.available) throw new ApiError(`Phòng ${previewRoomName(body.room_id)} không thể sử dụng: ${option?.detail ?? "không tồn tại"}`, 409, null);
    applyChange(target, body.room_id, previewUser.full_name, body.reason);
    return structuredClone(target);
  }, [server, applyChange]);

  const loadHistory = useCallback(async (sessionId: string): Promise<RoomChange[]> => {
    if (scenarioRef.current === "history-loading") return new Promise<RoomChange[]>(() => undefined);
    await wait(400);
    if (scenarioRef.current === "history-error" && armedRef.current) {
      armedRef.current = false;
      throw new ApiError("Không tải được lịch sử đổi phòng; vui lòng thử lại", 503, null);
    }
    return structuredClone(server().history[sessionId] ?? []);
  }, [server]);

  function chooseScenario(value: Scenario) {
    scenarioRef.current = value;
    armedRef.current = true;
    setScenario(value);
  }

  function reset() {
    serverRef.current = initialPreviewServer();
    armedRef.current = true;
    clockRef.current = 0;
    refreshView();
    setNotice("");
    setChangeId(null);
    setHistoryId(null);
  }

  const changing = view.sessions.find((item) => item.id === changeId);
  const viewing = view.sessions.find((item) => item.id === historyId);
  const listed = view.sessions.filter((item) => !item.id.startsWith("rival-"))
    .sort((a, b) => a.session_date.localeCompare(b.session_date) || a.shift_code.localeCompare(b.shift_code) || a.class_name.localeCompare(b.class_name, "vi"));

  return <main className="flex h-svh min-h-[640px] overflow-hidden bg-pororo-content text-[#173E51]">
    <AdminSidebar activeView="schedule" menu={consultantMenu} ariaLabel="Điều hướng tư vấn viên" collapsed={collapsed} mobileOpen={mobileOpen}
      user={previewUser} onCollapsedChange={setCollapsed} onNavigate={() => setMobileOpen(false)} onCloseMobile={() => setMobileOpen(false)} onLogout={() => undefined} />
    {mobileOpen && <button type="button" aria-label="Đóng menu" onClick={() => setMobileOpen(false)} className="fixed inset-0 z-40 bg-[#032F3D]/45 lg:hidden" />}
    <section className="flex min-w-0 flex-1 flex-col">
      <AdminHeader title="Lịch học" user={previewUser} sectionLabel="Tư vấn viên" roleLabel="Tư vấn viên"
        onToggleSidebar={() => setCollapsed((value) => !value)} onOpenMobile={() => setMobileOpen(true)} onLogout={() => undefined} />
      <div className="flex-1 overflow-y-auto p-4 sm:p-6 lg:p-8">
        <div className="mx-auto w-full max-w-[1380px] space-y-5">
          <section className="space-y-4 rounded-2xl border border-pororo-border bg-pororo-card p-5 text-pororo-ink shadow-sm sm:p-6" aria-label="Điều khiển Preview">
            <div>
              <p className="text-xs font-bold uppercase tracking-wide text-pororo-active">Preview giao diện · chưa gắn vào màn chính thức</p>
              <h2 className="mt-1 text-xl font-extrabold">Đổi phòng và Lịch sử đổi phòng</h2>
              <p className="mt-1 text-sm text-pororo-ink/80">Dữ liệu mẫu, không gọi API. Thời điểm mô phỏng: Thứ 2 · 23/11/2026 19:00 (ca 1 hôm nay đã bắt đầu, ca 2 chưa bắt đầu).</p>
            </div>
            <div className="flex flex-wrap items-end gap-3">
              <div className="min-w-64 flex-1 sm:max-w-md">
                <FormField id="preview-scenario" label="Kịch bản mô phỏng">
                  <Select id="preview-scenario" value={scenario} onChange={(event) => chooseScenario(event.target.value as Scenario)}>
                    {(Object.keys(scenarios) as Scenario[]).map((key) => <option key={key} value={key}>{scenarios[key]}</option>)}
                  </Select>
                </FormField>
              </div>
              <Button variant="secondary" onClick={reset}>Khôi phục dữ liệu mẫu</Button>
            </div>
          </section>

          <section className="space-y-5 rounded-2xl border border-[#D6EAED] bg-white p-5 shadow-sm sm:p-7" aria-label="Danh sách buổi học mẫu">
            <div><h2 className="text-xl font-extrabold text-[#064B60]">Hủy buổi & Học bù</h2><p className="text-sm text-[#5A7886]">Tuần {formatDate(PREVIEW_WEEK)} đến {formatDate(addDays(PREVIEW_WEEK, 6))} · {listed.length} buổi</p></div>
            {notice && <p role="status" className="rounded-lg bg-[#D9F1F4] p-3 text-[#064B60]">{notice}</p>}
            <div className="space-y-3">{listed.map((item) => {
              const started = previewStarted(item);
              const changes = view.history[item.id]?.length ?? 0;
              return <article key={item.id} className="rounded-xl border border-[#D6EAED] p-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <p className="font-bold text-[#064B60]">{item.class_name} · {weekdayLabel(item.session_date)} {formatDate(item.session_date)} · {shiftLabels[item.shift_code]}</p>
                    <p className="mt-1 text-sm text-[#486577]">{item.teacher_name} · Phòng {item.room_name}</p>
                    <p className="mt-1 text-sm">{changes ? `Đã đổi phòng ${changes} lần` : "Buổi học thường"}</p>
                  </div>
                  <span className="rounded-full bg-[#D9F1F4] px-3 py-1 text-sm font-semibold text-[#064B60]">{sessionStatusLabels[item.status]}</span>
                </div>
                {item.cancellation_reason && <p className="mt-2 text-sm text-[#486577]">Lý do hủy: {item.cancellation_reason}</p>}
                <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-[#D6EAED] pt-3">
                  {item.status === "scheduled" && !started && <>
                    <Button onClick={() => setNotice("Hủy buổi giữ nguyên như màn hiện tại; không mô phỏng trong Preview này.")}>Hủy buổi</Button>
                    <Button variant="secondary" onClick={() => { setNotice(""); setChangeId(item.id); }}>Đổi phòng</Button>
                  </>}
                  {item.status === "scheduled" && started && <p className="mr-2 text-sm text-amber-800">Đã qua giờ bắt đầu; Consultant không thể hủy hoặc đổi phòng. Admin xử lý ngoại lệ.</p>}
                  {item.status === "cancelled" && <Button onClick={() => setNotice("Xếp học bù dùng form học bù đã cập nhật; không mô phỏng trong Preview này.")}>Xếp học bù</Button>}
                  <Button variant="secondary" onClick={() => setHistoryId(item.id)}>Lịch sử đổi phòng</Button>
                </div>
              </article>;
            })}</div>
          </section>
        </div>
      </div>
    </section>

    {changing && <RoomChangeModal key={changing.id} session={changing} loadOptions={loadOptions} submit={submit} onReload={refreshView}
      onClose={() => setChangeId(null)}
      onChanged={(updated, previous) => {
        setChangeId(null);
        refreshView();
        setNotice(`Đã đổi phòng buổi ${updated.class_name} · ${weekdayLabel(updated.session_date)} ${formatDate(updated.session_date)} từ ${previous} sang ${updated.room_name}. Lần đổi đã được ghi vào lịch sử.`);
      }} />}
    {viewing && <RoomHistoryModal key={viewing.id} session={viewing} loadHistory={loadHistory} onClose={() => setHistoryId(null)} />}
  </main>;
}
