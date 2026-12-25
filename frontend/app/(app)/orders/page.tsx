"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api, Order } from "@/lib/api";

export default function Orders() {
  const [orders, setOrders] = useState<Order[] | null>(null);
  useEffect(() => { api<Order[]>("/api/orders").then(setOrders); }, []);
  if (!orders) return <p className="text-stone-500">Loading…</p>;
  return (<div><h1 className="mb-3 text-xl font-semibold">Order history</h1>
    {orders.length === 0 && <p className="text-stone-500">No orders yet.</p>}
    <ul className="space-y-2">{orders.map((o) => (<li key={o.order_id}><Link href={`/orders/${o.order_id}`} className="card flex justify-between hover:border-brand-500">
      <span><span className="font-medium">{o.restaurant_name}</span><br /><span className="text-xs text-stone-500">{new Date(o.placed_at).toLocaleString()} · {o.items.map((i) => `${i.quantity}× ${i.name}`).join(", ")}</span></span>
      <span className="text-right"><span className="text-sm">₹{o.total}</span><br /><span className="text-xs font-medium text-brand-700">{o.status.replaceAll("_", " ")}</span></span></Link></li>))}</ul></div>);
}
