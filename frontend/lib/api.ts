export const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type ApiError = { code: string; message: string; details?: Record<string, unknown> };
export class ApiFailure extends Error {
  constructor(public status: number, public error: ApiError) { super(error.message); }
}

export const tokenStore = {
  get: () => (typeof window === "undefined" ? null : window.localStorage.getItem("tg_token")),
  set: (t: string) => window.localStorage.setItem("tg_token", t),
  clear: () => window.localStorage.removeItem("tg_token"),
};

export async function api<T>(path: string, init: RequestInit & { json?: unknown } = {}): Promise<T> {
  const headers: Record<string, string> = { ...(init.headers as Record<string, string>) };
  const t = tokenStore.get();
  if (t) headers.Authorization = `Bearer ${t}`;
  if (init.json !== undefined) { headers["Content-Type"] = "application/json"; init.body = JSON.stringify(init.json); }
  const res = await fetch(`${API}${path}`, { ...init, headers });
  if (res.status === 204) return undefined as T;
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    const err: ApiError = body?.error ?? { code: "HTTP_" + res.status, message: body?.detail ? JSON.stringify(body.detail) : res.statusText };
    if (res.status === 401 && typeof window !== "undefined" && !path.startsWith("/api/auth")) { tokenStore.clear(); window.location.href = "/login"; }
    throw new ApiFailure(res.status, err);
  }
  return body as T;
}

export type Dish = { id: string; restaurant_id: string; name: string; veg_type: string; jain_friendly: boolean; spice_level: number;
  allergens: string[]; price: number; prep_minutes: number; rating: number; eta_minutes: number; eligible: boolean; blocked_reasons: string[] };
export type Restaurant = { id: string; name: string; city: string; cuisine: string; description: string; description_flagged: boolean;
  rating: number; is_open: boolean; open_hours: string; price_band: number; distance_km: number; travel_minutes: number };
export type CartLine = { dish_id: string; name: string; unit_price: number; quantity: number; line_total: number };
export type Cart = { restaurant_id: string | null; restaurant_name: string | null; items: CartLine[]; subtotal: number; delivery_fee: number;
  total: number; eta_minutes: number | null; item_count: number; is_empty: boolean; warnings: string[] };
export type Preview = { confirmation_id: string; expires_at: string; restaurant_name: string; items: CartLine[]; subtotal: number;
  delivery_fee: number; total: number; eta_minutes: number; delivery_address: string; requires_high_value_confirmation: boolean; warnings: string[] };
export type Order = { order_id: string; status: string; restaurant_name: string; items: CartLine[]; subtotal: number; delivery_fee: number;
  total: number; eta_minutes: number; delivery_address: string; placed_at: string; can_cancel: boolean;
  history: { status: string; at: string; note: string }[] };
export type Profile = { id: string; email: string | null; name: string; diet: string; allergens: string[]; unverifiable_allergens: string[];
  city: string; address: string; budget: number | null };
export type SearchHit = { restaurant: Restaurant; dishes: Dish[] };
export type SearchResult = { results: SearchHit[]; total_restaurants: number; excluded_by_safety_count: number;
  excluded_examples: { dish: string; restaurant: string; reason: string }[] };
