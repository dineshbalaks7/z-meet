import { useCallback, useEffect, useRef, useState } from "react";

/** Read-only requests may run on mount. Mutations never belong in this hook. */
export function useRead<T>(load: () => Promise<T>, enabled = true) {
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(enabled);
  const [error, setError] = useState<unknown>(null);
  const loadRef = useRef(load);
  const mounted = useRef(false);
  const sequence = useRef(0);

  useEffect(() => {
    loadRef.current = load;
  });

  const refresh = useCallback(() => {
    if (!enabled) return;
    const id = ++sequence.current;
    setLoading(true);
    setError(null);
    void loadRef
      .current()
      .then(value => {
        if (mounted.current && id === sequence.current) setData(value);
      })
      .catch((reason: unknown) => {
        if (mounted.current && id === sequence.current) setError(reason);
      })
      .finally(() => {
        if (mounted.current && id === sequence.current) setLoading(false);
      });
  }, [enabled]);

  useEffect(() => {
    mounted.current = true;
    let cancelled = false;
    if (enabled) {
      const id = ++sequence.current;
      void loadRef
        .current()
        .then(value => {
          if (!cancelled && mounted.current && id === sequence.current) {
            setData(value);
          }
        })
        .catch((reason: unknown) => {
          if (!cancelled && mounted.current && id === sequence.current) {
            setError(reason);
          }
        })
        .finally(() => {
          if (!cancelled && mounted.current && id === sequence.current) {
            setLoading(false);
          }
        });
    }
    return () => {
      cancelled = true;
      mounted.current = false;
    };
  }, [enabled]);

  return { data, loading, error, refresh, setData };
}
