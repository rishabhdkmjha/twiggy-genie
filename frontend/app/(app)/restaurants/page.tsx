"use client";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { api, ApiFailure, SearchResult } from "@/lib/api";

const empty = { query: "", cuisine: "", max_price: "", min_rating: "", max_eta_minutes: "" };

export default function Restaurants() {
  const [q, setQ] = useState(empty);
  const request = useRef<AbortController | null>(null);
  const [res, setRes] = useState<SearchResult | null>(null); const [err, setErr] = useState(""); const [loading, setLoading] = useState(false);
  async function search(filters: typeof empty) {
    request.current?.abort();
    const ctrl = new AbortController();
    request.current = ctrl;
    setLoading(true); setErr(""); setRes(null);
    const p = new URLSearchParams();
    for (const [key, value] of Object.entries(filters)) if (value.trim()) p.set(key, value.trim());
    window.history.replaceState(null, "", p.size ? `?${p}` : "/restaurants");
    p.set("limit", "20");
    try {
      const data = await api<SearchResult>(`/api/restaurants?${p}`, { signal: ctrl.signal });
      if (!ctrl.signal.aborted) setRes(data);
    } catch (e) {
      if (!ctrl.signal.aborted) setErr(e instanceof ApiFailure ? e.error.message : "Search failed. Please try again.");
    } finally { if (!ctrl.signal.aborted) setLoading(false); }
  }
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const filters = { ...empty };
    for (const key of Object.keys(empty) as (keyof typeof empty)[]) filters[key] = params.get(key) ?? "";
    setQ(filters);
    search(filters);
    return () => request.current?.abort();
  }, []);
  const f = (k: keyof typeof q, ph: string, type = "text") => <input className="input" type={type} aria-label={ph} placeholder={ph}
    {...(k === "min_rating" ? { min: 0, max: 5, step: 0.1 } : type === "number" ? { min: 1 } : {})} value={q[k]} onChange={(e) => setQ({ ...q, [k]: e.target.value })} />;
  return (<div>
    <form className="card mb-4 grid gap-2 sm:grid-cols-6" onSubmit={(e) => { e.preventDefault(); search(q); }}>
      <div className="sm:col-span-2">{f("query", "Dish or restaurant")}</div>{f("cuisine", "Cuisine")}{f("max_price", "Max ₹ / dish", "number")}{f("min_rating", "Min rating", "number")}{f("max_eta_minutes", "Max ETA min", "number")}
      <button className="btn sm:col-span-5">{loading ? "Searching…" : "Search"}</button>
      <button type="button" className="btn-ghost" onClick={() => { setQ(empty); search(empty); }}>Reset</button></form>
    <p className="mb-3 text-sm text-stone-500">Results are automatically filtered to your diet and allergens. Closed restaurants are hidden.</p>
    {err && <p role="alert" className="text-red-600">{err}</p>}
    {res && res.excluded_by_safety_count > 0 && <p className="mb-3 rounded-lg bg-amber-50 p-2 text-sm text-amber-800">{res.excluded_by_safety_count} matching dishes hidden for your safety (e.g. {res.excluded_examples[0]?.reason}).</p>}
    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
      {res?.results.map(({ restaurant: r, dishes }) => (
        <Link key={r.id} href={`/restaurants/${r.id}`} className="card block hover:border-brand-500">
          <div className="flex justify-between"><h3 className="font-semibold">{r.name}</h3><span className="text-sm">⭐ {r.rating}</span></div>
          <p className="text-xs text-stone-500">{r.cuisine} · {r.distance_km} km · {r.travel_minutes} min travel · {r.open_hours}</p>
          <p className="mt-1 text-xs text-stone-400" title="Restaurant-provided text, treated as untrusted data">{r.description}</p>
          <ul className="mt-2 text-sm">{dishes.map((d) => <li key={d.id} className="flex justify-between"><span>{d.name}</span><span>₹{d.price} · {d.eta_minutes}m</span></li>)}</ul>
        </Link>))}
      {res && res.results.length === 0 && <p className="text-stone-500">No safe matches. Try relaxing a filter.</p>}
    </div></div>);
}
