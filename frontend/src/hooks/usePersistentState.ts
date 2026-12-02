// useState that survives reloads via localStorage. Storage can be unavailable
// (private mode, blocked cookies), so every access is guarded.
import { useEffect, useState } from "react";

export function usePersistentState<T>(key: string, initial: T) {
  const storageKey = `stocksentry:${key}`;
  const [value, setValue] = useState<T>(() => {
    try {
      const raw = window.localStorage.getItem(storageKey);
      return raw === null ? initial : (JSON.parse(raw) as T);
    } catch {
      return initial;
    }
  });

  useEffect(() => {
    try {
      window.localStorage.setItem(storageKey, JSON.stringify(value));
    } catch {
      /* storage unavailable: keep the in-memory value */
    }
  }, [storageKey, value]);

  return [value, setValue] as const;
}
