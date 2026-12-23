import { useCallback, useEffect, useState } from "react";
import type { Page } from "@/lib/api";
import { api } from "@/lib/api-client";
import { useAuth } from "../AuthProvider";

/** A long list that loads page by page. */
export function useList<T extends object>(path: string, key: keyof T) {
  const { user } = useAuth();
  const [rows, setRows] = useState<T[]>();
  const [next, setNext] = useState(0);
  const [error, setError] = useState("");

  const load = useCallback(
    async (page: number) => {
      const result = await api<Page<T>>("GET", `${path}?page=${page}`);
      if (!result.ok) return setError(result.error.code);
      setError("");
      setNext(result.data.next ? page + 1 : 0);
      // Something new on page 1 moves the last row of page 1 to page 2. Do not show it twice.
      // shortcut: after a delete, one row can be missing until the list opens again.
      setRows((old = []) => {
        const shown = page === 1 ? [] : old;
        return [...shown, ...result.data.results.filter((row) => !shown.some((other) => other[key] === row[key]))];
      });
    },
    [path, key],
  );

  // First wait until we know who this is, because the answer shows what is mine.
  const who = user === undefined ? undefined : (user?.id ?? 0);
  useEffect(() => {
    if (who !== undefined) void load(1);
  }, [who, load]);

  return { rows, setRows, error, more: next ? () => load(next) : undefined };
}
