"use client";
import { use, useCallback, useEffect, useState } from "react";
import { api, ApiFailure, Order } from "@/lib/api";
import { Timeline } from "@/components/Timeline";
import { useOrderEvents } from "@/hooks/useOrderEvents";

export default function Track({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [o, setO] = useState<Order | null>(null); const [err, setErr] = useState("");
  const load = useCallback(() => api<Order>(`/api/orders/${id}`).then(setO).catch((e) => setErr(e.message)), [id]);
  useEffect(() => { load(); const t = setInterval(load, 10000); return () => clearInterval(t); }, [load]);
  useOrderEvents(useCallback((e) => { if (e.order_id === id) load(); }, [id, load]));
  async function cancel() { try { setO(await api<Order>(`/api/orders/${id}/cancel`, { method: "POST" })); } catch (e) { setErr(e instanceof ApiFailure ? e.error.message : "Failed"); } }
  if (!o) return <p className="text-stone-500">{err || "Loading…"}</p>;
  return (<div className="card max-w-xl"><h1 className="text-lg font-semibold">{o.restaurant_name}</h1>
    <p className="mb-3 text-xs text-stone-500">Order {o.order_id} · ETA ~{o.eta_minutes} min · {o.delivery_address}</p>
    <Timeline status={o.status} history={o.history} />
    <ul className="mt-4 border-t pt-2 text-sm">{o.items.map((i) => <li key={i.dish_id} className="flex justify-between"><span>{i.quantity} × {i.name}</span><span>₹{i.line_total}</span></li>)}
      <li className="flex justify-between font-semibold"><span>Total</span><span>₹{o.total}</span></li></ul>
    {err && <p role="alert" className="mt-2 text-sm text-red-600">{err}</p>}
    {o.can_cancel && <button className="btn-ghost mt-3" onClick={cancel}>Cancel order</button>}</div>);
}
