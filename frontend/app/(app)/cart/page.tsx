"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api, ApiFailure, Cart, Order, Preview } from "@/lib/api";

export default function CartPage() {
  const [cart, setCart] = useState<Cart | null>(null);
  const [preview, setPreview] = useState<Preview | null>(null);
  const [hvAsked, setHvAsked] = useState(false);
  const [placed, setPlaced] = useState<Order | null>(null);
  const [err, setErr] = useState(""); const [busy, setBusy] = useState(false);
  const load = () => api<Cart>("/api/cart").then(setCart);
  useEffect(() => { load().catch(() => setErr("Could not load cart. Refresh to retry.")); }, []);
  const run = async (fn: () => Promise<void>) => { setBusy(true); setErr(""); try { await fn(); } catch (e) { setErr(e instanceof ApiFailure ? e.error.message : "Failed"); } finally { setBusy(false); } };

  const qty = (id: string, q: number) => run(async () => { setPreview(null); setCart(await api<Cart>("/api/cart/items", { method: "POST", json: { dish_id: id, quantity: q, replace: true } })); });
  const doPreview = () => run(async () => { setPreview(null); setHvAsked(false); setPreview(await api<Preview>("/api/orders/preview", { method: "POST", json: {} })); });
  const place = () => run(async () => {
    if (!preview) return;
    if (preview.requires_high_value_confirmation && !hvAsked) { setHvAsked(true); return; }   // second explicit confirmation
    setPreview(null);
    setHvAsked(false);
    try {
      setPlaced(await api<Order>("/api/orders", { method: "POST", json: { confirmation_id: preview.confirmation_id, confirm_high_value: hvAsked } }));
    } catch (e) {
      if (!(e instanceof ApiFailure) || e.status >= 500 || e.error.code === "CONFIRMATION_USED") {
        setErr("We couldn't verify the order. Check Orders before trying again.");
        return;
      }
      setErr(e.error.message);
      await load().catch(() => setErr("Your cart may have changed. Refresh before retrying."));
    }
  });

  if (placed) return (<div className="card text-center"><p className="text-xl font-semibold text-emerald-700">Order placed 🎉</p>
    <p className="my-2 text-sm">₹{placed.total} · ETA ~{placed.eta_minutes} min</p><Link className="btn" href={`/orders/${placed.order_id}`}>Track order</Link></div>);
  if (!cart) return <p role="status">{err || "Loading…"} {err && <button className="btn-ghost" onClick={() => location.reload()}>Retry</button>}</p>;
  if (cart.is_empty) return <div className="card">{err && <p role="alert">{err}</p>}<p>Your cart is empty.</p><Link href="/chat" className="btn mt-3">Ask Genie</Link></div>;
  return (<div className="grid gap-4 md:grid-cols-2">
    <section className="card"><h1 className="mb-1 text-lg font-semibold">Cart · {cart.restaurant_name}</h1>
      <ul className="divide-y">{cart.items.map((i) => (<li key={i.dish_id} className="flex items-center justify-between py-2 text-sm">
        <span>{i.name}<br /><span className="text-stone-400">₹{i.unit_price} each</span></span>
        <span className="flex items-center gap-2"><button className="btn-ghost" aria-label="decrease" onClick={() => qty(i.dish_id, i.quantity - 1)} disabled={busy}>−</button>{i.quantity}
          <button className="btn-ghost" aria-label="increase" onClick={() => qty(i.dish_id, i.quantity + 1)} disabled={busy}>+</button>
          <button className="text-red-600" onClick={() => qty(i.dish_id, 0)} disabled={busy}>Remove</button></span></li>))}</ul>
      <p className="mt-3 text-right text-sm">Subtotal ₹{cart.subtotal} · Delivery ₹{cart.delivery_fee} · <strong>Total ₹{cart.total}</strong></p>
      {cart.warnings.map((w) => <p key={w} className="text-xs text-red-600">{w}</p>)}
      <button className="btn mt-3 w-full" onClick={doPreview} disabled={busy}>Preview order</button></section>
    <section className="card"><h2 className="mb-2 text-lg font-semibold">Order preview</h2>
      {err && <p role="alert" className="mb-2 rounded bg-red-50 p-2 text-sm text-red-700">{err}</p>}
      {!preview ? <p className="text-sm text-stone-500">Check the total and delivery address before confirming. Your preview lasts 10 minutes and resets if you change your cart or profile.</p> : (<>
        <ul className="text-sm">{preview.items.map((i) => <li key={i.dish_id} className="flex justify-between"><span>{i.quantity} × {i.name}</span><span>₹{i.line_total}</span></li>)}</ul>
        <p className="mt-2 text-sm">Deliver to: {preview.delivery_address}</p>
        <p className="text-sm">ETA ~{preview.eta_minutes} min · <strong>Total ₹{preview.total}</strong></p>
        {preview.warnings.map((w) => <p key={w} className="mt-1 text-xs text-amber-700">{w}</p>)}
        {hvAsked && <p className="mt-2 rounded bg-amber-50 p-2 text-sm text-amber-800">This order is above ₹2000. Please confirm once more.</p>}
        <button className="btn mt-3 w-full" onClick={place} disabled={busy}>{hvAsked ? "Yes, place this high-value order" : "Confirm & place order"}</button></>)}
    </section></div>);
}
