const STEPS = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"];
export function Timeline({ status, history }: { status: string; history: { status: string; at: string }[] }) {
  if (status === "CANCELLED") return <p className="rounded bg-red-50 p-2 text-red-700">This order was cancelled.</p>;
  const idx = STEPS.indexOf(status);
  return (<ol className="space-y-2">{STEPS.map((s, i) => {
    const at = history.find((h) => h.status === s)?.at;
    return (<li key={s} className={`flex items-center gap-3 text-sm ${i <= idx ? "text-stone-900" : "text-stone-400"}`}>
      <span className={`h-3 w-3 rounded-full ${i < idx ? "bg-emerald-500" : i === idx ? "bg-brand-500 ring-4 ring-brand-100" : "bg-stone-300"}`} />
      <span className="font-medium">{s.replaceAll("_", " ")}</span>{at && <span className="text-xs text-stone-400">{new Date(at).toLocaleTimeString()}</span>}</li>);
  })}</ol>);
}
