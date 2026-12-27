# Gemini evaluation · No recorded run

[Project overview](../../README.md) · [Testing guide](../../docs/TESTING_GUIDE.md#optional-gemini-checks) · [Rule-based results](latest_rule-based.md)

> [!NOTE]
> The recorded evaluation environment had no `GEMINI_API_KEY`. No Gemini requests were scored. Success rate, latency, token use and cost are **unmeasured**.

## What has been checked?

| Evidence | Meaning |
| --- | --- |
| [Provider implementation](../../backend/app/agents/gemini.py) | The adapter translates messages and tool definitions for the Gemini SDK. |
| [Request conversion tests](../../backend/tests/test_gemini_request.py) | Local checks cover request construction. They cannot establish live model acceptance or quality. |
| [Rule-based report](latest_rule-based.md) | A separate planner exercised the MCP workflow. Its score belongs only to that planner. |

## Record a first result

Use a private process environment for `GEMINI_API_KEY` and a supported `GEMINI_MODEL`. Check the account's usage limits before running these commands from the project root with the Python environment active. Model requests may incur charges.

```bash
python backend/scripts/check_gemini.py
python evaluation/runner.py --provider gemini --limit 1
```

Inspect the tool calls, selected dish and resulting cart. Once that single case works, remove `--limit 1` for the full sample. The [runner](../runner.py) writes a timestamped JSON artifact on a completed evaluation and replaces this Markdown summary. Record the model, run date and target alongside published results.

For a deployed check, verify the provider configured on the server separately. Passing `--base-url` to the runner sends the locally selected planner's tool calls to that API.
