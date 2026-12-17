// Single source of truth for everything the screens show.
//
// The current snapshot is small (hundreds of rows), so it is fetched once and
// kept in memory: pages filter and search locally with no extra requests.
// Any change on the server (upload, alert update, settings, demo reset) calls
// refresh(), which reloads everything together, so the KPI strip, charts,
// tables and badges can never disagree. Data older than 60 s is refetched when
// the browser tab regains focus.
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { api, ApiError } from "../services/api";
import type { AlertUpdate, Item, Run, Settings, Summary } from "../types";

interface DataState {
  summary: Summary | null;
  items: Item[];
  runs: Run[];
  settings: Settings | null;
  loading: boolean; // first load only
  refreshing: boolean; // background reloads
  error: string | null;
  loadedAt: number;
}

interface DataContextValue extends DataState {
  refresh: () => Promise<void>;
  updateAlert: (alertId: number, body: AlertUpdate) => Promise<Item>;
  itemById: (id: number) => Item | undefined;
  selectedItemId: number | null;
  openItem: (id: number) => void;
  closeItem: () => void;
}

const DataContext = createContext<DataContextValue | null>(null);
const STALE_AFTER_MS = 60_000;

export function DataProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<DataState>({
    summary: null,
    items: [],
    runs: [],
    settings: null,
    loading: true,
    refreshing: false,
    error: null,
    loadedAt: 0,
  });
  const [selectedItemId, setSelectedItemId] = useState<number | null>(null);
  const inflight = useRef<Promise<void> | null>(null);
  const rerun = useRef(false);

  const refresh = useCallback((): Promise<void> => {
    // A refresh asked for while one is running must not reuse the older
    // response (it may predate the change that triggered it). Queue exactly one
    // follow-up and resolve both callers when that follow-up finishes.
    if (inflight.current) {
      rerun.current = true;
      return inflight.current.then(() => (inflight.current ? inflight.current : undefined));
    }
    setState((s) => ({ ...s, refreshing: !s.loading }));
    const p: Promise<void> = Promise.all([api.summary(), api.items(), api.runs(), api.settings()])
      .then(([summary, items, runs, settings]) => {
        setState({ summary, items, runs, settings, loading: false, refreshing: false, error: null, loadedAt: Date.now() });
      })
      .catch((err: unknown) => {
        const message = err instanceof ApiError ? err.message : "Could not load inventory data.";
        setState((s) => ({ ...s, loading: false, refreshing: false, error: message }));
      })
      .finally(() => {
        inflight.current = null;
        if (rerun.current) {
          rerun.current = false;
          void refresh();
        }
      });
    inflight.current = p;
    return p;
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  // Revalidate stale data when the user returns to the tab.
  const loadedAtRef = useRef(0);
  loadedAtRef.current = state.loadedAt;
  useEffect(() => {
    const onFocus = () => {
      if (Date.now() - loadedAtRef.current > STALE_AFTER_MS) void refresh();
    };
    window.addEventListener("focus", onFocus);
    return () => window.removeEventListener("focus", onFocus);
  }, [refresh]);

  const updateAlert = useCallback(
    async (alertId: number, body: AlertUpdate) => {
      const updated = await api.updateAlert(alertId, body);
      // Show the confirmed server state immediately, then re-sync aggregates.
      setState((s) => ({ ...s, items: s.items.map((i) => (i.id === updated.id ? updated : i)) }));
      void refresh();
      return updated;
    },
    [refresh],
  );

  const value = useMemo<DataContextValue>(
    () => ({
      ...state,
      refresh,
      updateAlert,
      itemById: (id: number) => state.items.find((i) => i.id === id),
      selectedItemId,
      openItem: setSelectedItemId,
      closeItem: () => setSelectedItemId(null),
    }),
    [state, refresh, updateAlert, selectedItemId],
  );

  return <DataContext.Provider value={value}>{children}</DataContext.Provider>;
}

export function useInventoryData(): DataContextValue {
  const ctx = useContext(DataContext);
  if (!ctx) throw new Error("useInventoryData must be used inside DataProvider");
  return ctx;
}
