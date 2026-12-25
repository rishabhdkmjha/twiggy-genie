"use client";
import { useEffect } from "react";
import { tokenStore } from "@/lib/api";

export default function Home() {
  useEffect(() => { window.location.replace(tokenStore.get() ? "/chat" : "/login"); }, []);
  return <p className="p-8 text-stone-500">Loading…</p>;
}
