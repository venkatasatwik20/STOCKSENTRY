// STOCKSENTRY brand mark: three shelf rails, one with a dashed (unaccounted) slot.
export function BrandMark({ tone = "dark" }: { tone?: "dark" | "light" }) {
  const fg = tone === "dark" ? "#202923" : "#FFFFFF";
  return (
    <span className="flex items-center gap-2.5">
      <svg viewBox="0 0 32 32" className="h-8 w-8 shrink-0" aria-hidden>
        <rect width="32" height="32" rx="6" fill="#28634E" />
        <rect x="7" y="8" width="18" height="4" fill="#DDE8DF" />
        <rect x="7" y="14" width="10" height="4" fill="#DDE8DF" />
        <rect x="18.5" y="14.5" width="6" height="3" fill="none" stroke="#DDE8DF" strokeWidth="1" strokeDasharray="1.5 1" />
        <rect x="7" y="20" width="18" height="4" fill="#DDE8DF" />
      </svg>
      <span className="font-display text-[1.05rem] font-bold" style={{ color: fg, letterSpacing: "0.02em" }}>
        STOCKSENTRY
      </span>
    </span>
  );
}
