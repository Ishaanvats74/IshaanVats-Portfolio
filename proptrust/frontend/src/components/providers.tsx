"use client";

import { QueryClient, QueryClientProvider, useMutation, useQueryClient } from "@tanstack/react-query";
import { createContext, useContext, useEffect, useState, useSyncExternalStore } from "react";
import { CheckCircle2, X, AlertCircle } from "lucide-react";
import { authStore, notify } from "@/lib/api";

const ThemeContext = createContext({ toggle: () => {} });
export const useTheme = () => useContext(ThemeContext);
export function useUser() { return useSyncExternalStore(authStore.subscribe, authStore.snapshot, authStore.serverSnapshot); }

export function Providers({ children }: { children: React.ReactNode }) {
  const [client] = useState(() => new QueryClient({ defaultOptions: { queries: { staleTime: 15000, retry: 1, refetchOnWindowFocus: true } } }));
  const [toast, setToast] = useState<{ message: string; kind: string } | null>(null);
  useEffect(() => {
    authStore.hydrate();
    const saved = localStorage.getItem("proptrust-theme");
    const dark = saved ? saved === "dark" : window.matchMedia("(prefers-color-scheme: dark)").matches;
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    const listener = (event: Event) => setToast((event as CustomEvent).detail);
    window.addEventListener("proptrust-toast", listener);
    return () => window.removeEventListener("proptrust-toast", listener);
  }, []);
  useEffect(() => { if (!toast) return; const timer = setTimeout(() => setToast(null), 6000); return () => clearTimeout(timer); }, [toast]);
  function toggle() {
    const theme = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = theme; localStorage.setItem("proptrust-theme", theme);
  }
  return <QueryClientProvider client={client}><ThemeContext.Provider value={{ toggle }}>{children}
    {toast && <div className={`toast ${toast.kind}`} role={toast.kind === "error" ? "alert" : "status"}>{toast.kind === "error" ? <AlertCircle size={18} /> : <CheckCircle2 size={18} />}<span>{toast.message}</span><button className="icon-button" aria-label="Dismiss notification" onClick={() => setToast(null)}><X size={16} /></button></div>}
  </ThemeContext.Provider></QueryClientProvider>;
}

export function useAction<T, R = unknown>(action: (input: T) => Promise<R>, message = "Saved", onSuccess?: (data: R) => void) {
  const queryClient = useQueryClient();
  return useMutation({ mutationFn: action, onSuccess: data => { void queryClient.invalidateQueries(); notify(message); onSuccess?.(data); }, onError: error => notify(error.message, "error") });
}
