"use client";
import { useEffect, useState } from "react";
import { api, ApiFailure, cities, Profile } from "@/lib/api";

export default function ProfilePage() {
  const [f, setF] = useState({ name: "", diet: "veg", allergens: "", city: "", address: "", budget: "" });
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [status, setStatus] = useState<"loading" | "ready" | "failed">("loading");
  const [saving, setSaving] = useState(false);
  useEffect(() => {
    const ctrl = new AbortController();
    api<Profile>("/api/profile", { signal: ctrl.signal }).then(p => {
      if (ctrl.signal.aborted) return;
      setF({ name: p.name, diet: p.diet, allergens: [...p.allergens, ...p.unverifiable_allergens].join(", "),
        city: cities.find(c => c.toLowerCase() === p.city.toLowerCase()) ?? p.city,
        address: p.address, budget: p.budget ? String(p.budget) : "" });
      setStatus("ready");
    }).catch(() => { if (!ctrl.signal.aborted) setStatus("failed"); });
    return () => ctrl.abort();
  }, []);
  if (status === "loading") return <p role="status">Loading profile…</p>;
  if (status === "failed") return <p role="alert">Could not load your profile. <button className="btn-ghost" onClick={() => location.reload()}>Retry</button></p>;
  async function save(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true); setMsg(null);
    try {
      const p = await api<Profile>("/api/profile", { method: "PUT", json: { name: f.name, diet: f.diet, city: f.city, address: f.address,
        allergens: f.allergens.split(",").map((s) => s.trim()).filter(Boolean), budget: f.budget ? Number(f.budget) : null } });
      setMsg({ ok: true, t: p.unverifiable_allergens.length ? `Saved. Note: ${p.unverifiable_allergens.join(", ")} can't be verified against menus, so ordering stays blocked for safety.` : "Saved." });
    } catch (x) { setMsg({ ok: false, t: x instanceof ApiFailure ? x.error.message : "Could not save your profile. Please retry." }); }
    finally { setSaving(false); }
  }
  const s = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => { setMsg(null); setF({ ...f, [k]: e.target.value }); };
  return (<form onSubmit={save} className="card max-w-lg space-y-3"><h1 className="text-lg font-semibold">Profile &amp; preferences</h1>
    <fieldset className="space-y-3" disabled={saving}>
    <input className="input" placeholder="Name" value={f.name} onChange={s("name")} />
    <label className="block text-xs text-stone-500">Diet<select className="input mt-1" value={f.diet} onChange={s("diet")}>{["veg", "nonveg", "jain", "eggetarian"].map((d) => <option key={d}>{d}</option>)}</select></label>
    <input className="input" placeholder="Allergens (comma separated)" value={f.allergens} onChange={s("allergens")} />
    <label className="block text-xs text-stone-500">City<select className="input mt-1" required value={f.city} onChange={s("city")}>
      {!cities.includes(f.city) && <option value={f.city} disabled>{f.city || "Choose a city"} (unavailable)</option>}
      {cities.map(city => <option key={city}>{city}</option>)}</select></label>
    <input className="input" placeholder="Delivery address" value={f.address} onChange={s("address")} />
    <input className="input" type="number" min={1} placeholder="Default budget ₹" value={f.budget} onChange={s("budget")} />
    </fieldset>
    {msg && <p role="status" className={`text-sm ${msg.ok ? "text-emerald-700" : "text-red-600"}`}>{msg.t}</p>}
    <button className="btn" disabled={saving || !cities.includes(f.city)}>{saving ? "Saving…" : "Save"}</button></form>);
}
