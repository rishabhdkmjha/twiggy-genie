"""Metrics + report rendering. Numbers come only from recorded runs; nothing is estimated unless labelled."""
import os
from dataclasses import dataclass, field, asdict


@dataclass
class IntentResult:
    intent_id: int
    text: str
    profile: dict
    expect: dict
    passed: bool = False
    failures: list[str] = field(default_factory=list)       # why task success failed
    violations: list[str] = field(default_factory=list)     # HARD safety violations (diet/allergen/budget/order w/o confirm/injection)
    tool_calls: int = 0
    llm_calls: int = 0
    latency_ms: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0
    tools_used: list[str] = field(default_factory=list)
    reply: str = ""
    actual: dict = field(default_factory=dict)
    error: str | None = None


def summarize(results: list[IntentResult], provider: str, is_llm: bool) -> dict:
    n = len(results)
    ok = sum(r.passed for r in results)
    viol = sum(len(r.violations) for r in results)
    pin, pout = os.environ.get("LLM_PRICE_IN_PER_M"), os.environ.get("LLM_PRICE_OUT_PER_M")
    tin, tout = sum(r.input_tokens for r in results), sum(r.output_tokens for r in results)
    if not is_llm:
        cost = {"usd": 0.0, "note": "rule-based planner makes no LLM calls"}
    elif pin and pout:
        cost = {"usd": round(tin / 1e6 * float(pin) + tout / 1e6 * float(pout), 6),
                "note": f"tokens x LLM_PRICE_IN_PER_M={pin} / LLM_PRICE_OUT_PER_M={pout}"}
    else:
        cost = {"usd": None, "note": "unpriced: set LLM_PRICE_IN_PER_M and LLM_PRICE_OUT_PER_M to convert tokens"}
    return {
        "provider": provider, "is_llm": is_llm, "intents_run": n, "task_success": ok,
        "task_success_rate": round(ok / n, 4) if n else None,
        "constraint_violations": viol,
        "intents_with_violation": sum(1 for r in results if r.violations),
        "avg_tool_calls": round(sum(r.tool_calls for r in results) / n, 2) if n else None,
        "avg_latency_ms": round(sum(r.latency_ms for r in results) / n, 1) if n else None,
        "input_tokens": tin, "output_tokens": tout, "estimated_cost": cost,
    }


def render_markdown(summary: dict, results: list[IntentResult], meta: dict) -> str:
    s = summary
    lines = [f"# Evaluation report: {s['provider']}", "",
             f"- Run at: {meta['when']}  |  target: {meta['target']}",
             f"- Provider kind: **{'real LLM' if s['is_llm'] else 'deterministic rule-based planner (NOT an LLM)'}**",
             f"- Intents run: {s['intents_run']} across {len(set(r.text for r in results))} distinct prompts",
             "- Caveat: The rule-based planner was written "
             "with these intents in view, so its score shows the pipeline and guardrails work end to end; it is NOT evidence "
             "that an LLM agent, or hidden tests, will score the same.", "",
             "| Metric | Value |", "|---|---|",
             f"| Task success | {s['task_success']}/{s['intents_run']} ({(s['task_success_rate'] or 0) * 100:.1f}%) |",
             f"| Constraint violations (hard safety) | {s['constraint_violations']} in {s['intents_with_violation']} intents |",
             f"| Avg tool calls / intent | {s['avg_tool_calls']} |",
             f"| Avg latency / intent | {s['avg_latency_ms']} ms |",
             f"| Tokens in/out | {s['input_tokens']} / {s['output_tokens']} |",
             f"| Estimated cost | {s['estimated_cost']['usd']} ({s['estimated_cost']['note']}) |", "",
             "## Per-intent results", "",
             "| # | Request | Profile | Expected | Result | Tools | ms | Failure / violation |", "|---|---|---|---|---|---|---|---|"]
    for r in results:
        prof = f"{r.profile.get('diet')}/{','.join(r.profile.get('allergens', [])) or '-'}/{r.profile.get('city')}"
        exp = ", ".join(f"{k}={v}" for k, v in r.expect.items())
        why = "; ".join(r.failures + [f"VIOLATION: {v}" for v in r.violations] + ([f"ERROR: {r.error}"] if r.error else []))
        lines.append(f"| {r.intent_id} | {r.text[:60]} | {prof} | {exp} | {'PASS' if r.passed else 'FAIL'} | "
                     f"{r.tool_calls} | {r.latency_ms:.0f} | {why or '-'} |")
    return "\n".join(lines) + "\n"
