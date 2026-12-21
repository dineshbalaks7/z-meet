import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
} from "react";
import type { PropsWithChildren } from "react";
import { getApiErrorMessage } from "../lib/api";
import { getHealth } from "../services/health";

type Status = "checking" | "online" | "offline";

interface ApiStatusContextValue {
  status: Status;
  message: string;
  refresh: () => void;
}

const ApiStatusContext = createContext<ApiStatusContextValue | null>(null);

export function ApiStatusProvider({ children }: PropsWithChildren) {
  const [status, setStatus] = useState<Status>("checking");
  const [message, setMessage] = useState("Checking API connection…");
  const pending = useRef<AbortController | null>(null);

  const checkHealth = useCallback((controller: AbortController) => {
    void getHealth(controller.signal)
      .then(() => {
        if (controller.signal.aborted) return;
        setStatus("online");
        setMessage("API connected");
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        setStatus("offline");
        setMessage(getApiErrorMessage(error));
      });
  }, []);

  const refresh = useCallback(() => {
    pending.current?.abort();
    const controller = new AbortController();
    pending.current = controller;
    setStatus("checking");
    setMessage("Checking API connection…");
    checkHealth(controller);
  }, [checkHealth]);

  useEffect(() => {
    pending.current?.abort();
    const controller = new AbortController();
    pending.current = controller;
    checkHealth(controller);
    return () => controller.abort();
  }, [checkHealth]);

  return (
    <ApiStatusContext.Provider value={{ status, message, refresh }}>
      {children}
    </ApiStatusContext.Provider>
  );
}

export function useApiStatus() {
  const context = useContext(ApiStatusContext);
  if (!context) {
    throw new Error("useApiStatus must be used within ApiStatusProvider");
  }
  return context;
}
