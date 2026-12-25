"use client";
import { useState } from "react";
import Link from "next/link";
import { api, ApiFailure, cities, tokenStore } from "@/lib/api";

const DIETS = ["veg", "nonveg", "jain", "eggetarian"];

export function AuthForm({ mode }: { mode: "login" | "signup" }) {
  const [f, setF] = useState({ email: "", password: "", diet: "veg", allergens: "", city: "Bengaluru", budget: "" });
  const [err, setErr] = useState(""); const [busy, setBusy] = useState(false);
  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setF({ ...f, [k]: e.target.value });

  async function submit(e: React.FormEvent) {
    e.preventDefault(); setBusy(true); setErr("");
    try {
      const body = mode === "login" ? { email: f.email, password: f.password } : {
        email: f.email, password: f.password, diet: f.diet, city: f.city,
        allergens: f.allergens.split(",").map((s) => s.trim()).filter(Boolean),
        ...(f.budget ? { budget: Number(f.budget) } : {}),
      };
      const r = await api<{ token: string }>(`/api/auth/${mode === "login" ? "login" : "register"}`, { method: "POST", json: body });
      tokenStore.set(r.token); window.location.href = "/chat";
    } catch (x) { setErr(x instanceof ApiFailure ? x.error.message : "Could not connect. Check your internet connection and try again."); } finally { setBusy(false); }
  }

  return (
    <main className="mx-auto flex min-h-screen max-w-md flex-col justify-center px-4">
      <h1 className="mb-1 text-3xl font-bold text-brand-600">Twiggy Genie</h1>
      <p className="mb-6 text-stone-500">{mode === "login" ? "Welcome back. Hungry?" : "Create your account. Genie remembers your diet and allergens."}</p>
      <form onSubmit={submit} className="card space-y-3">
        <input className="input" type="email" placeholder="Email" required value={f.email} onChange={set("email")} />
        <input className="input" type="password" placeholder="Password (min 8 characters)" required minLength={8} value={f.password} onChange={set("password")} />
        {mode === "signup" && (<>
          <label className="block text-xs text-stone-500">Diet
            <select className="input mt-1" value={f.diet} onChange={set("diet")}>{DIETS.map((d) => <option key={d}>{d}</option>)}</select></label>
          <input className="input" placeholder="Allergens, comma separated (e.g. peanut, dairy)" value={f.allergens} onChange={set("allergens")} />
          <div className="grid grid-cols-2 gap-3">
            <select className="input" aria-label="City" value={f.city} onChange={set("city")}>{cities.map(city => <option key={city}>{city}</option>)}</select>
            <input className="input" type="number" min={1} placeholder="Default budget ₹" value={f.budget} onChange={set("budget")} />
          </div></>)}
        {err && <p role="alert" className="text-sm text-red-600">{err}</p>}
        <button className="btn w-full" disabled={busy}>{busy ? "Please wait…" : mode === "login" ? "Log in" : "Sign up"}</button>
      </form>
      <p className="mt-4 text-center text-sm text-stone-500">
        {mode === "login" ? <>New here? <Link className="text-brand-600" href="/signup">Create an account</Link></>
          : <>Have an account? <Link className="text-brand-600" href="/login">Log in</Link></>}
      </p>
    </main>
  );
}
