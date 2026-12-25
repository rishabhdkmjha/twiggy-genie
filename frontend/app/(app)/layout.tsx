"use client";
import Link from "next/link";
import { useEffect } from "react";
import { usePathname } from "next/navigation";
import { api, tokenStore } from "@/lib/api";

const LINKS = [["/chat", "Genie"], ["/restaurants", "Browse"], ["/cart", "Cart"], ["/orders", "Orders"], ["/profile", "Profile"]];

export default function AppLayout({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  useEffect(() => {
    if (!tokenStore.get()) window.location.replace("/login");
    const syncLogin = (e: StorageEvent) => {
      if (e.key === "tg_token" || e.key === null) window.location.replace("/");
    };
    window.addEventListener("storage", syncLogin);
    return () => window.removeEventListener("storage", syncLogin);
  }, []);
  async function logout() { try { await api("/api/auth/logout", { method: "POST" }); } catch {} tokenStore.clear(); window.location.href = "/login"; }
  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-10 border-b border-stone-200 bg-white/90 backdrop-blur">
        <nav className="mx-auto flex max-w-6xl items-center gap-1 overflow-x-auto px-3 py-2 text-sm">
          <span className="mr-3 hidden sm:block font-bold text-brand-600">Twiggy Genie</span>
          {LINKS.map(([href, label]) => (
            <Link key={href} href={href} className={`rounded-md px-1.5 sm:px-3 py-1.5 ${path.startsWith(href) ? "bg-brand-100 text-brand-700" : "text-stone-600 hover:bg-stone-100"}`}>{label}</Link>))}
          <button onClick={logout} className="ml-auto whitespace-nowrap rounded-md px-1.5 sm:px-3 py-1.5 text-stone-500 hover:bg-stone-100">Log out</button>
        </nav>
      </header>
      <div className="mx-auto max-w-6xl p-3 sm:p-4">{children}</div>
    </div>
  );
}
