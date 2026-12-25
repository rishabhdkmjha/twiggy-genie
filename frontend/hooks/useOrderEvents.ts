"use client";
import { useEffect } from "react";
import { API, tokenStore } from "@/lib/api";

/** G3: live order-status pushes (SSE). Calls onStatus for each change. */
export function useOrderEvents(onStatus: (e: { order_id: string; status: string }) => void) {
  useEffect(() => {
    const ctrl = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    let retry = 1000;
    async function connect() {
      try {
        const res = await fetch(`${API}/api/events`, { headers: { Authorization: `Bearer ${tokenStore.get()}` }, signal: ctrl.signal });
        if (res.status === 401 || res.status === 403) return;
        if (!res.ok || !res.body) throw new Error("Live tracking unavailable");
        const reader = res.body.getReader(); const dec = new TextDecoder(); let buf = "";
        for (;;) {
          const { done, value } = await reader.read(); if (done) break;
          buf += dec.decode(value, { stream: true });
          let i: number;
          while ((i = buf.indexOf("\n\n")) >= 0) {
            const raw = buf.slice(0, i); buf = buf.slice(i + 2);
            if (/^event: ready/m.test(raw)) retry = 1000;
            if (/^event: order_status/m.test(raw)) { const dl = /^data: (.+)$/m.exec(raw)?.[1]; if (dl) onStatus(JSON.parse(dl)); }
          }
        }
      } catch { /* aborted or offline */ }
      if (!ctrl.signal.aborted) {
        timer = setTimeout(connect, retry);
        retry = Math.min(retry * 2, 30000);
      }
    }
    void connect();
    return () => { ctrl.abort(); clearTimeout(timer); };
  }, [onStatus]);
}
