import { redirect } from "next/navigation";

export default async function AttemptIndex({ params }: { params: Promise<{ id: string }> }) {
  redirect(`/attempt/${(await params).id}/vault`);
}
