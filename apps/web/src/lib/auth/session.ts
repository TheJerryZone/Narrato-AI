import "server-only";

import { cookies } from "next/headers";
import { SESSION_COOKIE } from "@/lib/auth/constants";

export async function getSessionToken(): Promise<string | undefined> {
  return (await cookies()).get(SESSION_COOKIE)?.value;
}

export async function setSessionCookie(
  token: string,
  expiresAt: string,
  remember: boolean,
): Promise<void> {
  const cookieStore = await cookies();
  const expires = new Date(expiresAt);
  cookieStore.set(SESSION_COOKIE, token, {
    httpOnly: true,
    sameSite: "lax",
    path: "/",
    secure: process.env.NODE_ENV === "production",
    ...(remember && Number.isFinite(expires.getTime()) ? { expires } : {}),
  });
}

export async function clearSessionCookie(): Promise<void> {
  (await cookies()).delete(SESSION_COOKIE);
}
