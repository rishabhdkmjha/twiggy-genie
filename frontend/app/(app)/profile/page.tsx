"use client";
import { useEffect, useState } from "react";
import { api, ApiFailure, Profile } from "@/lib/api";

export default function ProfilePage() {
  const [f, setF] = useState({ name: "", diet: "veg", allergens: "", city: "", address: "", budget: "" });
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  useEffect(() => { api<Profile>("/api/profile").then((p) => setF({ name: p.name, diet: p.diet, allergens: [...p.allergens, ...p.unverifiable_allergens].join(", "), city: p.city, address: p.address, budget: p.budget ? String(p.budget) : "" })); }, []);
  async function save(e: React.FormEvent) {
    e.preventDefault();
    try {
      const p = await api<Profile>("/api/profile", { method: "PUT", json: { name: f.name, diet: f.diet, city: f.city, address: f.address,
        allergens: f.allergens.split(",").map((s) => s.trim()).filter(Boolean), budget: f.budget ? Number(f.budget) : null } });
      setMsg({ ok: true, t: p.unverifiable_allergens.length ? `Saved. Note: ${p.unverifiable_allergens.join(", ")} can't be verified against menus, so ordering stays blocked for safety.` : "Saved." });
    } catch (x) { setMsg({ ok: false, t: x instanceof ApiFailure ? x.error.message : "Failed" }); }
  }
  const s = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setF({ ...f, [k]: e.target.value });
  return (<form onSubmit={save} className="card max-w-lg space-y-3"><h1 className="text-lg font-semibold">Profile &amp; preferences</h1>
    <input className="input" placeholder="Name" value={f.name} onChange={s("name")} />
    <label className="block text-xs text-stone-500">Diet<select className="input mt-1" value={f.diet} onChange={s("diet")}>{["veg", "nonveg", "jain", "eggetarian"].map((d) => <option key={d}>{d}</option>)}</select></label>
    <input className="input" placeholder="Allergens (comma separated)" value={f.allergens} onChange={s("allergens")} />
    <input className="input" placeholder="City" value={f.city} onChange={s("city")} />
    <input className="input" placeholder="Delivery address" value={f.address} onChange={s("address")} />
    <input className="input" type="number" min={1} placeholder="Default budget ₹" value={f.budget} onChange={s("budget")} />
    {msg && <p role="status" className={`text-sm ${msg.ok ? "text-emerald-700" : "text-red-600"}`}>{msg.t}</p>}
    <button className="btn">Save</button></form>);
}
