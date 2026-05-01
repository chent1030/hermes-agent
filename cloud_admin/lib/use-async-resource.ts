"use client";

import { useEffect, useState } from "react";

type ResourceLoader<T> = (token: string) => Promise<T>;

function errorMessage(exc: unknown, fallback: string): string {
  return exc instanceof Error ? exc.message : fallback;
}

export function useAsyncResource<T>(
  token: string | null | undefined,
  loader: ResourceLoader<T>,
  initialValue: T,
  fallbackError: string,
) {
  const [data, setData] = useState<T>(initialValue);
  const [error, setError] = useState<string | null>(null);

  async function reload() {
    if (!token) return null;
    const next = await loader(token);
    setData(next);
    setError(null);
    return next;
  }

  useEffect(() => {
    let active = true;

    async function load() {
      if (!token) return;
      try {
        const next = await loader(token);
        if (active) {
          setData(next);
          setError(null);
        }
      } catch (exc) {
        if (active) {
          setError(errorMessage(exc, fallbackError));
        }
      }
    }

    void load();

    return () => {
      active = false;
    };
  }, [fallbackError, loader, token]);

  return { data, error, setError, reload };
}
