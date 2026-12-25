"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { api, API, ApiFailure, conversationKey, tokenStore } from "@/lib/api";

export type Trace = { id: string; name: string; args: unknown; result?: { is_error: boolean; ms: number; summary: unknown } };
export type Msg = { role: "user" | "assistant" | "error"; text: string; traces?: Trace[]; gates?: string[] };

/** Streams /api/chat (SSE over fetch so we can send the Authorization header). */
export function useChat(onCartMayHaveChanged: () => void) {
  const [messages, setMessages] = useState<Msg[]>([]);
  const [busy, setBusy] = useState(false);
  const [pending, setPending] = useState(false);
  const sending = useRef(false);
  const convId = useRef<string | null>(null);

  const [restoring, setRestoring] = useState(true);
  const [restoreFailed, setRestoreFailed] = useState(false);
  useEffect(() => {
    const id = sessionStorage.getItem(conversationKey);
    if (!id) { setRestoring(false); return; }
    const ctrl = new AbortController();
    api<{ messages: Msg[]; has_pending_preview: boolean }>(`/api/chat/${encodeURIComponent(id)}`, { signal: ctrl.signal })
      .then(saved => {
        if (ctrl.signal.aborted) return;
        convId.current = id;
        setMessages(saved.messages);
        setPending(saved.has_pending_preview);
      }).catch(e => {
        if (ctrl.signal.aborted) return;
        if (e instanceof ApiFailure && e.status === 404) sessionStorage.removeItem(conversationKey);
        else setRestoreFailed(true);
      }).finally(() => { if (!ctrl.signal.aborted) setRestoring(false); });
    return () => ctrl.abort();
  }, []);

  const send = useCallback(async (text: string) => {
    if (restoring || restoreFailed || !text.trim() || sending.current) return;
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
      if (res.status === 401) {
        tokenStore.clear();
        window.location.replace("/login");
        return;
      }
      if (!res.ok || !res.body) throw new Error("Chat is unavailable. Check your cart and Orders before retrying.");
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
          if (ev === "start") {
            convId.current = d.conversation_id;
            sessionStorage.setItem(conversationKey, d.conversation_id);
          }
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
  }, [restoring, restoreFailed, onCartMayHaveChanged]);

  return { pending, messages, busy, send, restoring, restoreFailed };
}
