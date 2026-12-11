"use client";

import WeeklyScheduling from "@/features/scheduling/weekly-scheduling";

export default function RoomAllocationManager({ token }: { token: string }) {
  return <WeeklyScheduling token={token} title="Phân bổ phòng học" role="admin" />;
}
