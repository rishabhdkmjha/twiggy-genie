"use client";
import { useEffect, useState } from "react";
import { api, Profile, tokenStore } from "@/lib/api";

export function useProfile() {
  const [profile, setProfile] = useState<Profile | null>(null);
  useEffect(() => {
    if (!tokenStore.get()) { window.location.href = "/login"; return; }
    api<Profile>("/api/profile").then(setProfile).catch(() => {});
  }, []);
  return { profile, setProfile };
}
