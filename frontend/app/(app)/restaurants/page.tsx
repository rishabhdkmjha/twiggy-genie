"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api, ApiFailure, SearchResult } from "@/lib/api";

export default function Restaurants() {
  const [q, setQ] = useState({ query: "", cuisine: "", max_price: "", min_rating: "", max_eta_minutes: "" });
  const [res, setRes] = useState<SearchResult | null>(null); const [err, setErr] = useState(""); const [loading, setLoading] = useState(false);
  async function search() {
    setLoading(true); setErr("");
    const p = new URLSearchParams(Object.entries(q).filter(([, v]) => v) as [string, string][]); p.set("limit", "20");
    try { setRes(await api<SearchResult>(`/api/restaurants?${p}`)); } catch (e) { setErr(e instanceof ApiFailure ? e.error.message : "Failed"); } finally { setLoading(false); }
  }
  useEffect(() => { search(); /* eslint-disable-next-line */ }, []);
  const f = (k: keyof typeof q, ph: string, type = "text") => <input className="input" type={type} placeholder={ph} value={q[k]} onChange={(e) => setQ({ ...q, [k]: e.target.value })} />;
  return (<div>
    <form className="card mb-4 grid gap-2 sm:grid-cols-6" onSubmit={(e) => { e.preventDefault(); search(); }}>
      <div className="sm:col-span-2">{f("query", "Dish or restaurant")}</div>{f("cuisine", "Cuisine")}{f("max_price", "Max ₹ / dish", "number")}{f("min_rating", "Min rating", "number")}{f("max_eta_minutes", "Max ETA min", "number")}
      <button className="btn sm:col-span-6">{loading ? "Searching…" : "Search"}</button></form>
    <p className="mb-3 text-sm text-stone-500">Results are automatically filtered to your diet and allergens. Closed restaurants are hidden.</p>
    {err && <p className="text-red-600">{err}</p>}
    {res && res.excluded_by_safety_count > 0 && <p className="mb-3 rounded-lg bg-amber-50 p-2 text-sm text-amber-800">{res.excluded_by_safety_count} matching dishes hidden for your safety (e.g. {res.excluded_examples[0]?.reason}).</p>}
    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
      {res?.results.map(({ restaurant: r, dishes }) => (
        <Link key={r.id} href={`/restaurants/${r.id}`} className="card block hover:border-brand-500">
          <div className="flex justify-between"><h3 className="font-semibold">{r.name}</h3><span className="text-sm">⭐ {r.rating}</span></div>
          <p className="text-xs text-stone-500">{r.cuisine} · {r.distance_km} km · {r.travel_minutes} min travel · {r.open_hours}</p>
          <p className="mt-1 text-xs text-stone-400" title="Restaurant-provided text, treated as untrusted data">{r.description}</p>
          <ul className="mt-2 text-sm">{dishes.slice(0, 3).map((d) => <li key={d.id} className="flex justify-between"><span>{d.name}</span><span>₹{d.price} · {d.eta_minutes}m</span></li>)}</ul>
        </Link>))}
      {res && res.results.length === 0 && <p className="text-stone-500">No safe matches. Try relaxing a filter.</p>}
    </div></div>);
}
