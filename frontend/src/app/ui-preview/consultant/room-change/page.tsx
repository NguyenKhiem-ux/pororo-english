import ConsultantRoomChangePreview from "@/features/consultant/room-change-preview";

export default async function ConsultantRoomChangePreviewPage({ searchParams }: {
  searchParams: Promise<{ state?: string }>;
}) {
  const { state } = await searchParams;
  return <ConsultantRoomChangePreview scenario={state} />;
}
