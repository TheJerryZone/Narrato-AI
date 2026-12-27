"use client";
import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { saving } from "./client";

/** Reloads a page that was requested before the reader's last place was saved. */
export function Fresh() {
  const router = useRouter();
  useEffect(() => {
    const last = saving.last;
    saving.last = null;
    void last?.then(() => router.refresh());
  }, [router]);
  return null;
}
