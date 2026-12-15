"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { getSessions, revokeSession } from "@/lib/api/data";
import { normalizeApiError } from "@/lib/api/errors";
import { clearSessionCookie } from "@/lib/auth/session";
import {
  isAuthenticationExpired,
  sessionExpiryHref,
} from "@/lib/auth/session-expiry";

export async function revokeSessionAction(
  sessionId: string,
): Promise<{ ok: boolean; message?: string }> {
  let currentSession = false;
  try {
    const sessions = await getSessions();
    const session = sessions.find((item) => item.id === sessionId);
    if (!session) return { ok: false, message: "This session is no longer available." };
    await revokeSession(sessionId);
    currentSession = session.current;
    if (!currentSession) revalidatePath("/settings");
  } catch (error) {
    if (isAuthenticationExpired(error)) {
      redirect(sessionExpiryHref("/settings"));
    }
    return { ok: false, message: normalizeApiError(error).message };
  }
  if (currentSession) {
    await clearSessionCookie();
    redirect("/login?notice=signed_out");
  }
  return { ok: true };
}
