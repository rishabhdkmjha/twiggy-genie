"use client";
import Link from "next/link";
import { Cart } from "@/lib/api";

export function CartPanel({ cart }: { cart: Cart | null }) {
  return (
    <aside className="card" aria-label="Your cart">
      <h2 className="mb-2 font-semibold">Your cart</h2>
      {!cart || cart.is_empty ? <p className="text-sm text-stone-500">Empty. Ask Genie for something tasty.</p> : (<>
        <p className="mb-2 text-sm text-stone-500">{cart.restaurant_name}</p>
        <ul className="space-y-1 text-sm">{cart.items.map((i) => (
          <li key={i.dish_id} className="flex justify-between gap-2"><span>{i.quantity} × {i.name}</span><span>₹{i.line_total}</span></li>))}</ul>
        <dl className="mt-3 space-y-0.5 border-t pt-2 text-sm">
          <div className="flex justify-between"><dt>Subtotal</dt><dd>₹{cart.subtotal}</dd></div>
          <div className="flex justify-between"><dt>Delivery</dt><dd>₹{cart.delivery_fee}</dd></div>
          <div className="flex justify-between font-semibold"><dt>Total</dt><dd>₹{cart.total}</dd></div>
          {cart.eta_minutes && <div className="flex justify-between text-stone-500"><dt>ETA</dt><dd>~{cart.eta_minutes} min</dd></div>}
        </dl>
        {cart.warnings.map((w) => <p key={w} className="mt-2 text-xs text-red-600">{w}</p>)}
        <Link href="/cart" className="btn-ghost mt-3 w-full">Review &amp; checkout</Link></>)}
    </aside>
  );
}
