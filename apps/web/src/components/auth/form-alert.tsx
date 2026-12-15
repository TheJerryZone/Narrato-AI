export function FormAlert({
  tone,
  children,
  requestId,
}: {
  tone: "error" | "notice";
  children: React.ReactNode;
  requestId?: string;
}) {
  return (
    <div
      role={tone === "error" ? "alert" : "status"}
      className={
        tone === "error"
          ? "rounded-xl border border-danger/25 bg-danger/[0.07] px-4 py-3 text-sm text-silver-50"
          : "rounded-xl border border-electric-300/20 bg-electric-500/[0.08] px-4 py-3 text-sm text-silver-50"
      }
    >
      {children}
      {requestId && (
        <p className="mt-1 font-mono text-[11px] text-silver-500">Request ID: {requestId}</p>
      )}
    </div>
  );
}
