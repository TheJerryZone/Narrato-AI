export function BrandMark({ className = "size-8" }: { className?: string }) {
  return (
    <svg
      className={`${className} text-electric-300`}
      viewBox="0 0 40 40"
      fill="none"
      aria-hidden="true"
    >
      <path
        d="M8 25.5C8 16.4 14.7 9 23 9c4.4 0 7.8 2 9.5 5.5M32 14.5C32 23.6 25.3 31 17 31c-4.4 0-7.8-2-9.5-5.5"
        stroke="currentColor"
        strokeWidth="2.4"
        strokeLinecap="round"
      />
      <path
        d="M14 26V15l12 11V15"
        stroke="currentColor"
        strokeWidth="2.4"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}
