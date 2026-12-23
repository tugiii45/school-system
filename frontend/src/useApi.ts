import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api";

// Loads something from Django when a page opens.
// Call reload() after saving, so the page shows the change.
export function useApi<T>(path: string) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState("");
  const latest = useRef(0);

  const reload = useCallback(async () => {
    // If a newer request has started, ignore the answer to this older one.
    const request = ++latest.current;
    try {
      const result = await api<T>(path);
      if (request !== latest.current) return;
      setData(result);
      setError("");
    } catch (err) {
      if (request === latest.current) setError(err instanceof Error ? err.message : "Could not load.");
    }
  }, [path]);

  useEffect(() => {
    void reload();
  }, [reload]);

  return { data, error, reload };
}

// Today in the form Django and date boxes use: 2027-01-04
export const today = () => new Date().toLocaleDateString("en-CA");

export function formatDate(date: string) {
  return new Date(date).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
}

// "1500.50" becomes KES 1,500.50 and "1000.00" becomes KES 1,000
export function money(amount: string | number) {
  const value = Number(amount);
  const digits = Number.isInteger(value) ? 0 : 2;
  const text = Math.abs(value).toLocaleString("en-GB", { minimumFractionDigits: digits, maximumFractionDigits: digits });
  return `${value < 0 ? "-" : ""}KES ${text}`;
}

export function plural(count: number, word: string) {
  return `${count} ${word}${count === 1 ? "" : "s"}`;
}
