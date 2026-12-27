"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
} from "react";

const API_URL = "/api/backend";

type APIStatus = {
  connected: boolean;
  checking: boolean;
  retry: () => Promise<boolean>;
};
const APIStatusContext = createContext<APIStatus | null>(null);

export function APIStatusProvider({ children }: { children: React.ReactNode }) {
  const [connected, setConnected] = useState(false);
  const [checking, setChecking] = useState(true);

  const retry = useCallback(async () => {
    setChecking(true);
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 5_000);
    try {
      const response = await fetch(`${API_URL}/health`, {
        cache: "no-store",
        signal: controller.signal,
      });
      setConnected(response.ok);
      return response.ok;
    } catch {
      setConnected(false);
      return false;
    } finally {
      window.clearTimeout(timeout);
      setChecking(false);
    }
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void retry();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [retry]);

  return (
    <APIStatusContext.Provider value={{ connected, checking, retry }}>
      {children}
    </APIStatusContext.Provider>
  );
}

export function useAPIStatus() {
  const context = useContext(APIStatusContext);
  if (!context)
    throw new Error("useAPIStatus must be used inside APIStatusProvider");
  return context;
}

export function OfflinePanel({ title }: { title: string }) {
  return (
    <div className="offline-panel" role="status">
      <span className="offline-panel-mark" />
      <h3>{title}</h3>
      <p>
        The investigation service is temporarily unavailable. Please try again.
      </p>
    </div>
  );
}
