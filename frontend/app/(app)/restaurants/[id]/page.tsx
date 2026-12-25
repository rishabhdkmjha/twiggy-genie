"use client";
import { use, useEffect, useState } from "react";
import { api, ApiFailure, Dish, Restaurant } from "@/lib/api";

export default function Menu({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [m, setM] = useState<{ restaurant: Restaurant; dishes: Dish[] } | null>(null);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  useEffect(() => { api<{ restaurant: Restaurant; dishes: Dish[] }>(`/api/restaurants/${id}/menu`).then(setM).catch((e) => setMsg({ ok: false, text: e.message })); }, [id]);
  async function add(d: Dish) {
    try { await api("/api/cart/items", { method: "POST", json: { dish_id: d.id, quantity: 1 } }); setMsg({ ok: true, text: `Added ${d.name}` }); }
    catch (e) { setMsg({ ok: false, text: e instanceof ApiFailure ? e.error.message : "Failed" }); }
  }
  if (!m) return <p className="text-stone-500">{msg?.text ?? "Loading menu…"}</p>;
  const r = m.restaurant;
  return (<div>
    <h1 className="text-2xl font-bold">{r.name} <span className="text-base font-normal text-stone-500">⭐ {r.rating} · {r.cuisine}</span></h1>
    {!r.is_open && <p className="my-2 rounded bg-red-50 p-2 text-red-700">This restaurant is closed and cannot take orders.</p>}
    {msg && <p role="status" className={`my-2 text-sm ${msg.ok ? "text-emerald-700" : "text-red-600"}`}>{msg.text}</p>}
    <ul className="mt-3 divide-y rounded-xl border bg-white">{m.dishes.map((d) => (
      <li key={d.id} className={`flex items-center justify-between gap-3 p-3 ${d.eligible ? "" : "opacity-60"}`}>
        <div><p className="font-medium">{d.name} <span className="text-xs text-stone-400">{d.veg_type}{d.jain_friendly ? " · jain" : ""} · spice {d.spice_level}</span></p>
          <p className="text-xs text-stone-500">{d.allergens.length ? `Contains: ${d.allergens.join(", ")} · ` : ""}ETA {d.eta_minutes} min · ⭐ {d.rating}</p>
          {!d.eligible && <p className="text-xs text-red-600">{d.blocked_reasons[0]}</p>}</div>
        <div className="flex items-center gap-3"><span>₹{d.price}</span><button className="btn-ghost" disabled={!d.eligible || !r.is_open} onClick={() => add(d)}>Add</button></div>
      </li>))}</ul></div>);
}
