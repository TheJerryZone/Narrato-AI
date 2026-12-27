import Link from "next/link";
import type { ReactNode } from "react";
import { getSessionToken } from "@/lib/auth/session";
import "@/components/reading/reading.css";

export default async function ReaderLayout({ children }: { children: ReactNode }) {
  const signedIn = Boolean(await getSessionToken());
  return (
    <div className="rd">
      <nav className="rd-top" aria-label="Narrato">
        <Link href="/discover">Narrato</Link>
        <Link href="/discover">Discover</Link>
        {signedIn ? (
          <>
            <Link href="/library">Library</Link>
            <Link href="/deck">Studio</Link>
          </>
        ) : (
          <>
            <Link href="/login?next=/library">Sign in</Link>
            <Link href="/register?as=reader">Create account</Link>
          </>
        )}
      </nav>
      {children}
    </div>
  );
}
