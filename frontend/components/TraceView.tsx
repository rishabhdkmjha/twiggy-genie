"use client";
import { Trace } from "@/hooks/useChat";

export function TraceView({ traces, gates }: { traces?: Trace[]; gates?: string[] }) {
  if (!traces?.length && !gates?.length) return null;
  return (
    <details className="mb-2 rounded-lg border border-stone-200 bg-stone-50 text-xs" open={false}>
      <summary className="cursor-pointer select-none px-3 py-1.5 text-stone-600">
        {traces?.length ?? 0} tool call{traces?.length === 1 ? "" : "s"}{gates?.length ? ` · ${gates.length} safety gate${gates.length > 1 ? "s" : ""}` : ""}
      </summary>
      <ol className="space-y-2 px-3 pb-2">
        {traces?.map((t) => (
          <li key={t.id + t.name}>
            <div className="font-mono font-medium text-brand-700">{t.name}</div>
            <pre className="overflow-x-auto whitespace-pre-wrap text-stone-600">in: {JSON.stringify(t.args)}</pre>
            {t.result ? <pre className={`overflow-x-auto whitespace-pre-wrap ${t.result.is_error ? "text-red-600" : "text-emerald-700"}`}>
              {t.result.is_error ? "error" : "ok"} ({t.result.ms} ms): {JSON.stringify(t.result.summary)}</pre> : <span className="text-stone-400">running…</span>}
          </li>))}
        {gates?.map((g, i) => <li key={i} className="text-amber-700">🛡 Policy gate: {g}</li>)}
      </ol>
    </details>
  );
}
