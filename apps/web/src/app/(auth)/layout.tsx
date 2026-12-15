import type { ReactNode } from "react";
import { AuthScene } from "@/components/auth/auth-scene";

export default function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="min-h-svh bg-ink-950 lg:grid lg:grid-cols-[minmax(0,1.15fr)_minmax(480px,1fr)]">
      <AuthScene />
      <main className="relative -mt-10 flex justify-center px-6 pb-16 lg:mt-0 lg:items-center lg:px-14 lg:py-16">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-y-0 left-0 hidden w-px bg-gradient-to-b from-transparent via-electric-300/25 to-transparent lg:block"
        />
        <div className="relative w-full max-w-[420px]">{children}</div>
      </main>
    </div>
  );
}
