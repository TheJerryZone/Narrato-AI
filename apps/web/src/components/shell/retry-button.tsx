"use client";

import { RotateCw } from "lucide-react";
import { useRouter } from "next/navigation";
import { useTransition } from "react";
import { Button } from "@/components/ui/button";

export function RetryButton() {
  const router = useRouter();
  const [pending, startTransition] = useTransition();

  return (
    <Button
      className="mt-6"
      variant="secondary"
      disabled={pending}
      aria-busy={pending}
      onClick={() => startTransition(() => router.refresh())}
    >
      <RotateCw
        size={15}
        aria-hidden="true"
        className={pending ? "animate-spin" : undefined}
      />
      {pending ? "Refreshing…" : "Try again"}
    </Button>
  );
}
