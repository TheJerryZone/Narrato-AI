import { redirect } from "next/navigation";
import { logoutAction } from "@/app/(workspace)/actions";
import { EmailVerificationNotice } from "@/components/deck/email-verification-notice";
import { Fresh } from "@/components/reading/fresh";
import { Library } from "@/components/reading/library";
import { getApiClient } from "@/lib/api/client";
import { getMe } from "@/lib/api/data";
import { unwrapApiResponse } from "@/lib/api/errors";

export const metadata = { title: "Library" };

export default async function LibraryPage() {
  const found = await getApiClient().GET("/api/v1/reading/library");
  if (found.response.status === 401) redirect("/api/auth/expire?next=/library");
  const { user } = await getMe();
  return (
    <main className="rd-body">
      {!user.email_verified && (
        <EmailVerificationNotice email={user.email} purpose="comment and open work you are invited to" />
      )}
      <Fresh />
      <Library data={unwrapApiResponse(found)} />
      <form action={logoutAction} className="rd-tools">
        <span>Signed in as {user.email}</span>
        <button>Sign out</button>
      </form>
    </main>
  );
}
