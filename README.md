# claude-credit-saver

**Where did my Claude Code 5-hour limit go?** A local, zero-network analyzer plus a small skill that tells you, with numbers from *your own logs*,
what is burning usage and what each fix would save, and applies the safe fixes (auto-compact window, scheduled `claude -p` hardening).

> No login token is read. No data leaves your machine. Python 3 standard library only.

## The finding that surprised me

On my own machine (27,124 API calls, 157 sessions, ~6 weeks, mostly three very long sessions):

| Where the usage goes (relative weights: cache read 0.1, cache creation 2, output 5) | share |
|---|---|
| cache reads (re-reading the conversation on every call) | **59%** |
| cache creation | 30% |
| output tokens | 11% |

So **cost ≈ context size x number of calls**. Those sessions averaged **~380k tokens of context per call** (a fresh session starts around ~90–100k).
Measured on the same logs:

| Lever | Simulated effect |
|---|---|
| auto-compact window at 200k (`autoCompactWindow`) | **-21%** of weighted usage (compaction overhead included; sessions ranged -9% to -29%) |
| a fresh session per task (upper bound) | **-60%** |
| trim always-loaded files (CLAUDE.md + memory index) | my CLAUDE.md went **39,169 -> 8,666 chars (-78%, lossless: rarely-used sections moved to on-demand .md files)**. Simulated: **-4% to -7% of total usage**, but **-25% to -30% of a fresh session's per-call cost** |
| background-task notification wakeups | only 1.3% - not worth optimising |
| headless `claude -p` runs | 17% overall; in one evening window **37%**, because a reboot fired every missed scheduled job at once |

Output tokens - the thing most tips obsess over - were only 11%. And a bloated CLAUDE.md was **not** the main culprit either: conversation growth was.
Priority that the numbers support: **1) shorter/fresh sessions, 2) auto-compact window, 3) scheduled-run hardening, 4) trimming always-loaded files.**

## Use it

```bash
python scripts/analyze.py --hours 24          # report + simulated savings on your logs
python scripts/apply_settings.py              # dry run; add --apply to set autoCompactWindow (backup written)
python scripts/audit_context_files.py        # sizes of CLAUDE.md / memory index, biggest sections, what trimming would save (read-only)
python scripts/harden_scheduled_tasks.py      # Windows: list `claude -p` scheduled tasks; --apply = no boot catch-up + per-run budget cap
```

As a Claude Code skill: copy `skills/credit-saver/` to `~/.claude/skills/credit-saver/` (keep `scripts/` reachable) and ask "why did my limit run out?"

## How it differs from other tools (as of 2026-12-08, from their READMEs)

| Tool | Data source | Reduces spend? | Notes |
|---|---|---|---|
| ccusage (19.8k stars) | local logs | no, reports | great reports; does not simulate savings |
| Claude-Code-Usage-Monitor (8.8k) | local logs / optional OAuth API | no, warns | live dashboard |
| Vrakoss/claude-usage-guard | undocumented OAuth usage endpoint (reads login token) | yes, blocks at 95% | README says it fails open and is not a load-bearing control |
| codenote-net/cc-usage-guard | official statusline `rate_limits` | yes, stops session at threshold | macOS/Linux only |
| eltonylfgi-blip/claude-code-usage-guard | statusline, fallback local logs | mostly warns | manual statusLine edit |
| MohammadMD1383 usage-guard | statusline / OAuth poll | partly (handoff + commit at 95%) | Python 3 |
| **claude-credit-saver** | **local logs only** | analysis + safe config changes | per-component breakdown, simulated savings per lever, **scheduled-task hardening (boot catch-up, per-run budget)** |

None of the six READMEs describe a per-run budget for scheduled runs or the reboot catch-up burst. This repo does not replace the guards above
(it does not read your live quota); it answers "what should I change?" and applies it.

## Limits (be honest)
- Weighted units use public API price ratios. How the subscription limit weights cache reads/writes is **not documented** - read results as relative shares.
- `--max-budget-usd` is a client-side estimate, not your subscription limit.
- Sessions are classified as "headless" by the first message (`<command-message>`) or the `sdk-cli` entrypoint; check the printed counts against your own setup.
- `harden_scheduled_tasks.py` is Windows-only and was tested on one machine.

MIT License.
