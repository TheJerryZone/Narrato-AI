import type { Metadata } from "next";
import { cookies } from "next/headers";
import { GatewayExperience } from "@/components/gateway/gateway-experience";
import { SESSION_COOKIE } from "@/lib/auth/constants";

export const metadata: Metadata = {
  title: { absolute: "Narrato — The Gateway" },
};

export default async function GatewayPage() {
  const hasSession = (await cookies()).has(SESSION_COOKIE);
  return <GatewayExperience hasSession={hasSession} />;
}
