"use client";

import { useCallback } from "react";
import { apiRequest } from "@/lib/api/admin-api";
import type { RoomChangeSession, RoomChangeSlot } from "./room-change-modals";
import type { ManagedSession, RoomChange, RoomChangeBody, RoomOptions } from "./schedule-utils";

export function useSessionRoomApi(token: string, role: "admin" | "consultant") {
  const loadRoomOptions = useCallback((slot: RoomChangeSlot, signal: AbortSignal) => apiRequest<RoomOptions>(token, `/scheduling/room-options?${new URLSearchParams({
    class_id: slot.class_id, session_date: slot.session_date, shift_code: slot.shift_code, purpose: "room_change", session_id: slot.id,
  })}`, { signal }), [token]);
  const submitRoomChange = useCallback((session: RoomChangeSession, body: RoomChangeBody) => apiRequest<ManagedSession>(token,
    `${role === "admin" ? "/admin" : ""}/class-sessions/${session.id}/room`, { method: "PATCH", body: JSON.stringify(body) }), [token, role]);
  const loadHistory = useCallback(async (sessionId: string, signal: AbortSignal) => (
    await apiRequest<{ items: RoomChange[] }>(token, `/class-sessions/${sessionId}/room-changes`, { signal })
  ).items, [token]);

  return { loadRoomOptions, submitRoomChange, loadHistory };
}
