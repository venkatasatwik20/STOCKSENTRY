import { useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { Bell, FileText, LayoutGrid, ListChecks, Menu, Package, PanelLeftClose, PanelLeftOpen, ScanSearch, Search, Settings as SettingsIcon, Store, X } from "lucide-react";
import { usePersistentState } from "../hooks/usePersistentState";
import { Logo, ProductId } from "../components/Common";
import { ItemDrawer } from "../components/ItemDrawer";
import { PriorityBadge } from "../components/Badges";
import { useInventoryData } from "../hooks/useInventoryData";

const NAV = [
  { to: "/overview", label: "Overview", icon: LayoutGrid },
  { to: "/inventory", label: "Inventory", icon: Package },
  { to: "/detection", label: "Detection Centre", icon: ScanSearch },
  { to: "/alerts", label: "Alerts", icon: ListChecks },
  { to: "/reports", label: "Reports", icon: FileText },
  { to: "/settings", label: "Settings", icon: SettingsIcon },
];

const TITLES: Record<string, string> = {
  "/overview": "Overview",
  "/inventory": "Inventory",
  "/detection": "Detection Centre",
  "/alerts": "Alerts",
  "/reports": "Reports",
  "/settings": "Settings",
};

function useOutsideClose(open: boolean, close: () => void) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => ref.current && !ref.current.contains(e.target as Node) && close();
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && close();
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [open, close]);
  return ref;
}

export function AppLayout() {
  const location = useLocation();
  const [navOpen, setNavOpen] = useState(false);
  // Desktop sidebar can shrink to an icon rail to give tables and charts more room.
  const [railOnly, setRailOnly] = usePersistentState("nav.collapsed", false);
  const { items, openItem } = useInventoryData();
  const openAlertCount = items.filter((i) => i.alert && i.alert.status !== "resolved").length;
  const title = TITLES[location.pathname] ?? "Page not found";

  useEffect(() => {
    setNavOpen(false);
    document.title = `${title} | STOCKSENTRY`;
  }, [location.pathname, title]);

  // Keep focused form fields visible above the on-screen keyboard on phones.
  useEffect(() => {
    const onFocus = (e: FocusEvent) => {
      const el = e.target as HTMLElement;
      if (window.innerWidth < 768 && el.matches("input, textarea, select")) {
        window.setTimeout(() => el.scrollIntoView({ block: "center", behavior: "smooth" }), 300);
      }
    };
    document.addEventListener("focusin", onFocus);
    return () => document.removeEventListener("focusin", onFocus);
  }, []);

  const renderNav = (rail: boolean) => (
    <nav aria-label="Main" className={`on-dark flex flex-col gap-0.5 ${rail ? "px-2" : "px-3"}`}>
      {NAV.map(({ to, label, icon: Icon }) => (
        <NavLink
          key={to}
          to={to}
          end
          title={rail ? label : undefined}
          aria-label={rail ? (to === "/alerts" && openAlertCount > 0 ? `${label}, ${openAlertCount} open` : label) : undefined}
          className={({ isActive }) =>
            `relative flex min-h-[44px] items-center gap-3 rounded text-base font-medium ${rail ? "justify-center px-0" : "px-3"} ${
              isActive ? "bg-ledger-600 text-white shadow-[inset_3px_0_0_#7FB99A]" : "text-ledger-300 hover:bg-ledger-700 hover:text-white"
            }`
          }
        >
          <Icon className="h-[18px] w-[18px] shrink-0" aria-hidden />
          {!rail && <span className="flex-1">{label}</span>}
          {rail && to === "/alerts" && openAlertCount > 0 && (
            <span aria-hidden className="num absolute right-1 top-1 rounded-sm bg-ledger-600 px-1 text-[11px] leading-4 text-white">
              {openAlertCount}
            </span>
          )}
          {!rail && to === "/alerts" && openAlertCount > 0 && (
            <span className="num rounded-sm bg-ledger-600 px-1.5 text-sm text-white" aria-label={`${openAlertCount} open alerts`}>
              {openAlertCount}
            </span>
          )}
        </NavLink>
      ))}
    </nav>
  );
  const nav = renderNav(false);

  return (
    <div className={`min-h-[100dvh] lg:grid ${railOnly ? "lg:grid-cols-[64px_1fr]" : "lg:grid-cols-[232px_1fr]"}`}>
      <a href="#main" className="sr-only z-50 bg-surface px-3 py-2 focus:not-sr-only focus:fixed focus:left-2 focus:top-2">
        Skip to content
      </a>

      {/* Desktop sidebar */}
      <div className="hidden bg-ledger lg:block">
      <aside className="sticky top-0 flex h-[100dvh] flex-col py-5">
        <div className={`mb-6 ${railOnly ? "flex justify-center" : "px-6"}`}>
          <Link to="/" aria-label="STOCKSENTRY home page" className="on-dark rounded">
            <Logo compact={railOnly} />
          </Link>
        </div>
        {renderNav(railOnly)}
        <div className={`mt-auto ${railOnly ? "px-2" : "px-3"}`}>
          {!railOnly && <p className="mb-3 px-3 text-sm text-ledger-300">Detect the invisible. Recover the available.</p>}
          <button
            type="button"
            onClick={() => setRailOnly((v) => !v)}
            className={`on-dark flex min-h-[40px] w-full items-center gap-3 rounded text-sm text-ledger-300 hover:bg-ledger-700 hover:text-white ${railOnly ? "justify-center" : "px-3"}`}
            aria-label={railOnly ? "Expand menu" : "Collapse menu"}
            title={railOnly ? "Expand menu" : undefined}
          >
            {railOnly ? <PanelLeftOpen className="h-[18px] w-[18px]" aria-hidden /> : <PanelLeftClose className="h-[18px] w-[18px]" aria-hidden />}
            {!railOnly && "Collapse menu"}
          </button>
        </div>
      </aside>
      </div>

      {/* Mobile navigation drawer */}
      {navOpen && (
        <div className="fixed inset-0 z-40 bg-ledger/40 lg:hidden" onClick={() => setNavOpen(false)}>
          <aside className="drawer-in flex h-[100dvh] w-72 max-w-[85vw] flex-col bg-ledger py-4" onClick={(e) => e.stopPropagation()}>
            <div className="mb-4 flex items-center justify-between px-5">
              <Logo />
              <button type="button" onClick={() => setNavOpen(false)} className="on-dark flex h-11 w-11 items-center justify-center rounded text-white hover:bg-ledger-700" aria-label="Close menu">
                <X className="h-5 w-5" aria-hidden />
              </button>
            </div>
            {nav}
          </aside>
        </div>
      )}

      <div className="flex min-w-0 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center gap-3 border-b border-line bg-surface px-3 sm:px-6">
          <button type="button" onClick={() => setNavOpen(true)} className="btn-ghost h-11 w-11 px-0 lg:hidden" aria-label="Open menu">
            <Menu className="h-5 w-5" aria-hidden />
          </button>
          <h1 className="truncate text-lg font-semibold">{title}</h1>
          <div className="ml-auto flex items-center gap-1 sm:gap-2">
            <GlobalSearch />
            <Notifications openItem={openItem} />
            <ProfileMenu />
          </div>
        </header>
        <main id="main" className="flex-1 px-3 py-4 sm:px-6 sm:py-6">
          <div className="mx-auto max-w-[1360px]">
            <Outlet />
          </div>
        </main>
      </div>
      <ItemDrawer />
    </div>
  );
}

function GlobalSearch() {
  const { items, openItem } = useInventoryData();
  const navigate = useNavigate();
  const [q, setQ] = useState("");
  const [open, setOpen] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const ref = useOutsideClose(open || mobileOpen, () => {
    setOpen(false);
    setMobileOpen(false);
  });

  const matches = useMemo(() => {
    const t = q.trim().toLowerCase();
    if (!t) return [];
    return items.filter((i) => i.product_name.toLowerCase().includes(t) || i.product_id.toLowerCase().includes(t)).slice(0, 6);
  }, [q, items]);

  function submit(e: FormEvent) {
    e.preventDefault();
    if (!q.trim()) return;
    navigate(`/inventory?q=${encodeURIComponent(q.trim())}`);
    setOpen(false);
    setMobileOpen(false);
  }

  const form = (
    <form onSubmit={submit} role="search" className="relative w-full">
      <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-faint" aria-hidden />
      <label htmlFor="global-search" className="sr-only">
        Search products by name or SKU
      </label>
      <input
        id="global-search"
        type="search"
        autoComplete="off"
        className="field pl-9"
        placeholder="Search name or SKU"
        value={q}
        onChange={(e) => {
          setQ(e.target.value);
          setOpen(true);
        }}
        onFocus={() => setOpen(true)}
      />
      {open && q.trim() && (
        <div className="absolute left-0 right-0 top-full z-40 mt-1 rounded border border-line bg-surface shadow-pop">
          {matches.length === 0 ? (
            <p className="px-3 py-2.5 text-sm text-ink-soft">No products match “{q.trim()}”.</p>
          ) : (
            <ul>
              {matches.map((m) => (
                <li key={m.id}>
                  <button
                    type="button"
                    onClick={() => {
                      openItem(m.id);
                      setOpen(false);
                      setMobileOpen(false);
                    }}
                    className="flex min-h-[44px] w-full items-center justify-between gap-3 px-3 py-1.5 text-left hover:bg-paper"
                  >
                    <span className="min-w-0">
                      <span className="block truncate">{m.product_name}</span>
                      <ProductId id={m.product_id} />
                    </span>
                    <PriorityBadge priority={m.priority} />
                  </button>
                </li>
              ))}
              <li className="border-t border-line">
                <button type="submit" className="min-h-[40px] w-full px-3 text-left text-sm font-medium text-forest hover:bg-paper">
                  Show all results in Inventory
                </button>
              </li>
            </ul>
          )}
        </div>
      )}
    </form>
  );

  return (
    <div ref={ref}>
      <div className="hidden w-56 md:block lg:w-72">{form}</div>
      <button type="button" className="btn-ghost h-11 w-11 px-0 md:hidden" aria-label="Search products" onClick={() => setMobileOpen((v) => !v)}>
        <Search className="h-5 w-5" aria-hidden />
      </button>
      {mobileOpen && <div className="absolute left-0 right-0 top-16 z-40 border-b border-line bg-surface p-3 md:hidden">{form}</div>}
    </div>
  );
}

function Notifications({ openItem }: { openItem: (id: number) => void }) {
  const { items } = useInventoryData();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const ref = useOutsideClose(open, () => setOpen(false));
  const urgent = items.filter((i) => i.priority === "High" && i.alert && i.alert.status !== "resolved");

  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        className="btn-ghost relative h-11 w-11 px-0"
        aria-label={`High-priority alerts: ${urgent.length} unresolved`}
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
      >
        <Bell className="h-5 w-5" aria-hidden />
        {urgent.length > 0 && (
          <span className="num absolute right-1.5 top-1.5 flex h-[18px] min-w-[18px] items-center justify-center rounded-full bg-critical px-1 text-xs font-semibold text-white">
            {urgent.length}
          </span>
        )}
      </button>
      {open && (
        <div className="fixed left-3 right-3 top-16 z-40 rounded border border-line bg-surface shadow-pop sm:absolute sm:left-auto sm:right-0 sm:top-full sm:mt-1 sm:w-80">
          <p className="border-b border-line px-4 py-2.5 font-semibold">Unresolved high-priority alerts</p>
          {urgent.length === 0 ? (
            <p className="px-4 py-4 text-ink-soft">Nothing urgent. All high-priority alerts are resolved.</p>
          ) : (
            <ul className="max-h-80 overflow-y-auto">
              {urgent.map((i) => (
                <li key={i.id} className="border-b border-line last:border-0">
                  <button
                    type="button"
                    className="block min-h-[44px] w-full px-4 py-2 text-left hover:bg-paper"
                    onClick={() => {
                      openItem(i.id);
                      setOpen(false);
                    }}
                  >
                    <span className="block font-medium">{i.product_name}</span>
                    <span className="block text-sm text-ink-soft">
                      {i.finding_label}, score {i.score}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
          <button
            type="button"
            className="min-h-[44px] w-full border-t border-line px-4 text-left text-sm font-medium text-forest hover:bg-paper"
            onClick={() => {
              navigate("/alerts?priority=High");
              setOpen(false);
            }}
          >
            Open the alert list
          </button>
        </div>
      )}
    </div>
  );
}

function ProfileMenu() {
  const [open, setOpen] = useState(false);
  const navigate = useNavigate();
  const ref = useOutsideClose(open, () => setOpen(false));
  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        className="flex h-11 items-center gap-2 rounded px-1.5 hover:bg-paper"
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
      >
        <span className="flex h-8 w-8 items-center justify-center rounded-full bg-forest-tint text-forest-dark" aria-hidden>
          <Store size={16} strokeWidth={1.75} />
        </span>
        <span className="hidden text-left leading-tight xl:block">
          <span className="block text-sm font-medium">Demo store</span>
          <span className="block text-xs text-ink-faint">No sign-in</span>
        </span>
        <span className="sr-only">Store menu</span>
      </button>
      {open && (
        <div role="menu" className="absolute right-0 top-full z-40 mt-1 w-64 rounded border border-line bg-surface py-1 shadow-pop">
          <div className="border-b border-line px-4 py-2.5">
            <p className="font-medium">Demo store</p>
            <p className="text-sm text-ink-soft">This prototype has no sign-in. Every visitor sees the same synthetic store.</p>
          </div>
          <button
            role="menuitem"
            type="button"
            className="block min-h-[44px] w-full px-4 text-left hover:bg-paper"
            onClick={() => {
              navigate("/settings");
              setOpen(false);
            }}
          >
            Detection settings
          </button>
          <button
            role="menuitem"
            type="button"
            className="block min-h-[44px] w-full px-4 text-left hover:bg-paper"
            onClick={() => {
              navigate("/reports");
              setOpen(false);
            }}
          >
            Export reports
          </button>
        </div>
      )}
    </div>
  );
}
