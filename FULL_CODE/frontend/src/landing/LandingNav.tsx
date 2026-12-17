import { useEffect, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { Menu, X } from "lucide-react";
import { BrandMark } from "./BrandMark";

// On the landing page these are in-page anchors; from /demo they go back to the landing page.
const LINKS = [
  { id: "problem", label: "The problem" },
  { id: "demo", label: "Try it" },
  { id: "how", label: "How it works" },
  { id: "capabilities", label: "Capabilities" },
];

export function LandingNav() {
  const { pathname } = useLocation();
  const onLanding = pathname === "/";
  const [scrolled, setScrolled] = useState(false);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 8);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  const href = (id: string) => (onLanding ? `#${id}` : `/#${id}`);

  return (
    <header
      className={`sticky top-0 z-40 bg-paper/95 backdrop-blur-[2px] transition-[border-color] ${
        scrolled || open ? "border-b border-line" : "border-b border-transparent"
      }`}
    >
      <nav aria-label="Main" className="mx-auto flex h-[68px] max-w-[1200px] items-center gap-6 px-5 sm:px-8">
        <Link to="/" className="rounded" aria-label="STOCKSENTRY home" onClick={() => setOpen(false)}>
          <BrandMark />
        </Link>

        <ul className="mx-auto hidden items-center gap-1 lg:flex">
          {LINKS.map((l) => (
            <li key={l.id}>
              <a href={href(l.id)} className="inline-flex min-h-[44px] items-center rounded px-3 text-base text-ink-soft hover:text-ink">
                {l.label}
              </a>
            </li>
          ))}
        </ul>

        <div className="ml-auto flex items-center gap-2 lg:ml-0">
          <Link to="/overview" className="btn-primary hidden px-4 sm:inline-flex">
            Open dashboard
          </Link>
          <button
            type="button"
            className="btn-ghost h-11 w-11 px-0 lg:hidden"
            aria-expanded={open}
            aria-controls="mobile-menu"
            aria-label={open ? "Close menu" : "Open menu"}
            onClick={() => setOpen((v) => !v)}
          >
            {open ? <X className="h-5 w-5" aria-hidden /> : <Menu className="h-5 w-5" aria-hidden />}
          </button>
        </div>
      </nav>

      {open && (
        <div id="mobile-menu" className="border-t border-line bg-paper lg:hidden" data-lenis-prevent>
          <ul className="mx-auto max-w-[1200px] px-5 py-2 sm:px-8">
            {LINKS.map((l) => (
              <li key={l.id}>
                <a href={href(l.id)} onClick={() => setOpen(false)} className="flex min-h-[48px] items-center border-b border-line text-md text-ink">
                  {l.label}
                </a>
              </li>
            ))}
            <li className="py-3">
              <Link to="/overview" className="btn-primary w-full" onClick={() => setOpen(false)}>
                Open the live dashboard
              </Link>
            </li>
          </ul>
        </div>
      )}
    </header>
  );
}
