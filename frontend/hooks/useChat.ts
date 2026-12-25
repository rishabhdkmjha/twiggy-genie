"use client";
import { useCallback, useRef, useState } from "react";
import { API, tokenStore } from "@/lib/api";

export type Trace = { id: string; name: string; args: unknown; result?: { is_error: boolean; ms: number; summary: unknown } };
export type Msg = { role: "user" | "assistant" | "error"; text: string; traces?: Trace[]; gates?: string[] };

/** Streams /api/chat (SSE over fetch so we can send the Authorization header). */
export function useChat(onCartMayHaveChanged: () => void) {
  const [messages, setMessages] = useState<Msg[]>([]);
  const [busy, setBusy] = useState(false);
  const [pending, setPending] = useState(false);
  const sending = useRef(false);
  const convId = useRef<string | null>(null);

  const send = useCallback(async (text: string) => {
    if (!text.trim() || sending.current) return;
    sending.current = true;
    setPending(false);
    let complete = false;
    setBusy(true);
    setMessages((m) => [...m, { role: "user", text }, { role: "assistant", text: "", traces: [], gates: [] }]);
    const patch = (fn: (a: Msg) => Msg) => setMessages((m) => { const c = [...m]; c[c.length - 1] = fn(c[c.length - 1]); return c; });
    try {
      const res = await fetch(`${API}/api/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Authorization: `Bearer ${tokenStore.get()}` },
        body: JSON.stringify({ message: text, conversation_id: convId.current }),
      });
      if (!res.ok || !res.body) throw new Error(`Chat failed (${res.status})`);
      const reader = res.body.getReader(); const dec = new TextDecoder(); let buf = "";
      for (;;) {
        const { done, value } = await reader.read(); if (done) break;
        buf += dec.decode(value, { stream: true });
        let i: number;
        while ((i = buf.indexOf("\n\n")) >= 0) {
          const raw = buf.slice(0, i); buf = buf.slice(i + 2);
          const ev = /^event: (.+)$/m.exec(raw)?.[1]; const dl = /^data: (.+)$/m.exec(raw)?.[1];
          if (!ev || !dl) continue;
          const d = JSON.parse(dl);
          if (ev === "start") convId.current = d.conversation_id;
          else if (ev === "tool_call") patch((a) => ({ ...a, traces: [...(a.traces ?? []), { id: d.id, name: d.name, args: d.args }] }));
          else if (ev === "tool_result") { patch((a) => ({ ...a, traces: (a.traces ?? []).map((t) => (t.id === d.id && t.name === d.name ? { ...t, result: d } : t)) })); }
          else if (ev === "gate") patch((a) => ({ ...a, gates: [...(a.gates ?? []), d.reason ?? d.name] }));
          else if (ev === "text") patch((a) => ({ ...a, text: d.text }));
          else if (ev === "done") { complete = true; setPending(Boolean(d.has_pending_preview)); }
          else if (ev === "error") throw new Error(d.message);
        }
      }
      if (!complete) throw new Error("Connection lost. Check Orders and your cart before retrying.");
    } catch (e) {
      patch(() => ({ role: "error", text: e instanceof Error ? e.message : "Network error" }));
    } finally { sending.current = false; setBusy(false); onCartMayHaveChanged(); }
  }, [busy, onCartMayHaveChanged]);

  return { pending, messages, busy, send };
}
