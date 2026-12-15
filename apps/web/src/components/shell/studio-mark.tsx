import { initials } from "@/components/shell/initials";

export function StudioMark({
  organizationId,
  name,
  hasLogo,
  size = "md",
}: {
  organizationId: string;
  name: string;
  hasLogo: boolean;
  size?: "sm" | "md" | "lg";
}) {
  const dimension = { sm: "size-7 text-[10px]", md: "size-9 text-xs", lg: "size-16 text-lg" }[size];
  if (hasLogo) {
    return (
      // eslint-disable-next-line @next/next/no-img-element
      <img
        src={`/api/organizations/${organizationId}/logo`}
        alt=""
        className={`${dimension} shrink-0 rounded-lg border border-white/10 bg-ink-900 object-cover`}
      />
    );
  }
  return (
    <span
      aria-hidden="true"
      className={`${dimension} grid shrink-0 place-items-center rounded-lg border border-amber-300/25 bg-gradient-to-br from-amber-400/20 to-violet-500/10 font-semibold tracking-wide text-amber-300`}
    >
      {initials(name)}
    </span>
  );
}
