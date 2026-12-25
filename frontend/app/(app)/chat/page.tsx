"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { api, Cart } from "@/lib/api";
import { useChat } from "@/hooks/useChat";
import { useOrderEvents } from "@/hooks/useOrderEvents";
import { CartPanel } from "@/components/CartPanel";
import { TraceView } from "@/components/TraceView";

const SUGGESTIONS = ["Order something spicy under ₹300, no peanuts", "A vegetarian dinner without dairy under ₹350", "Chicken biryani for two", "Track my order"];

function Text({ text }: { text: string }) {  // minimal **bold** rendering; no HTML injection
  return <>{text.split(/(\*\*[^*]+\*\*)/g).map((p, i) => p.startsWith("**") ? <strong key={i}>{p.slice(2, -2)}</strong> : <span key={i}>{p}</span>)}</>;
}

export default function ChatPage() {
  const [cart, setCart] = useState<Cart | null>(null);
  const [input, setInput] = useState(""); const [live, setLive] = useState<string[]>([]);
  const refreshCart = useCallback(() => { api<Cart>("/api/cart").then(setCart).catch(() => {}); }, []);
  const { pending, messages, busy, send } = useChat(refreshCart);
  const bottom = useRef<HTMLDivElement>(null);
  useEffect(refreshCart, [refreshCart]);
  useEffect(() => { bottom.current?.scrollIntoView({ behavior: "smooth" }); }, [messages, live]);
  useOrderEvents(useCallback((e) => setLive((l) => [...l, `Order ${e.order_id.slice(0, 8)} is now ${e.status.replaceAll("_", " ")}`]), []));

  const awaitingConfirm = !busy && pending;
  const submit = (t: string) => { setInput(""); send(t); };

  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_300px]">
      <section className="card min-w-0 flex h-[calc(100dvh-7rem)] flex-col p-0">
        <div className="flex-1 space-y-3 overflow-y-auto p-4" aria-live="polite">
          {messages.length === 0 && (<div className="text-stone-500">
            <p className="mb-3 text-lg font-medium text-stone-800">What are you craving?</p><p className="mb-3 text-sm">Set your diet and allergies in <a className="underline" href="/profile">Profile</a> before ordering. Menu data cannot verify cross-contact.</p>
            <div className="flex flex-wrap gap-2">{SUGGESTIONS.map((s) => <button key={s} className="btn-ghost" onClick={() => submit(s)}>{s}</button>)}</div></div>)}
          {messages.map((m, i) => (
            <div key={i} className={m.role === "user" ? "flex justify-end" : ""}>
              <div className={`break-words max-w-[85%] whitespace-pre-wrap rounded-2xl px-4 py-2 text-sm ${m.role === "user" ? "bg-brand-600 text-white" : m.role === "error" ? "border border-red-300 bg-red-50 text-red-700" : "bg-stone-100"}`}>
                {m.role === "assistant" && <TraceView traces={m.traces} gates={m.gates} />}
                {m.text ? <Text text={m.text} /> : busy && i === messages.length - 1 ? <span className="animate-pulse text-stone-400">Genie is working…</span> : null}
              </div>
            </div>))}
          {live.map((l, i) => <p key={i} className="text-center text-xs text-emerald-700">🛵 {l}</p>)}
          <div ref={bottom} />
        </div>
        {awaitingConfirm && (
          <div className="flex items-center gap-2 border-t bg-brand-50 px-4 py-2 text-sm">
            <span className="flex-1">Ready to order?</span>
            <button className="btn-ghost" onClick={() => submit("no, let me change something")}>Change</button>
            <button className="btn" onClick={() => submit("confirm")}>Confirm order</button>
          </div>)}
        <form className="flex gap-2 border-t p-3" onSubmit={(e) => { e.preventDefault(); submit(input); }}>
          <input maxLength={2000} className="input min-w-0" placeholder="Tell Genie what you want…" value={input} onChange={(e) => setInput(e.target.value)} disabled={busy} aria-label="Message" />
          <button className="btn" disabled={busy || !input.trim()}>{busy ? "…" : "Send"}</button>
        </form>
      </section>
      <CartPanel cart={cart} />
    </div>
  );
}
