---
name: credit-saver
description: Keep Claude Code usage (5-hour / weekly limits) under control. Use when the user asks why their limit ran out, when the conversation context grows past ~300k tokens, before starting a long autonomous run, or before creating a scheduled `claude -p` task. Measures where usage goes from local logs, simulates savings, and applies safe fixes (auto-compact window, scheduled-task hardening).
---

# credit-saver

Usage cost of a Claude Code session is roughly **context size x number of calls**. Cache reads are the largest share in long sessions
(measured ~60%), cache creation ~30%, output ~10%. Therefore *shorter sessions beat every other trick.*

## 1. Measure first (no network, no token)
```
python <skill-dir>/../../scripts/analyze.py --hours 24
```
It prints the share per token type, headless-run share, notification-wakeup share, per-session average context and **simulated savings** for
(a) an auto-compact window and (b) a fresh session per task. Quote its numbers; never claim exact subscription-quota percentages
(the weighting of cache reads/writes in the subscription limit is not documented).

## 2. Act on the numbers
| Finding | Action |
|---|---|
| a session's average context > 300k, or last call > 400k | Tell the user: finish the current step, write a handoff file (goal, decisions, open tasks, file paths, IDs, failures), then `/clear` or start a new session and read the handoff. Do **not** keep working at 800k. |
| conversation keeps growing between tasks | `python scripts/apply_settings.py --apply` (sets `autoCompactWindow` = 200000, backup written). Add a "Compact instructions" section to CLAUDE.md: what must survive (user decisions, open tasks, paths, IDs, failed attempts) and what can go (image descriptions, long logs). |
| headless / scheduled runs > 15% of usage | `python scripts/harden_scheduled_tasks.py` (dry run) then `--apply`: turns off boot catch-up (a reboot otherwise fires every missed job at once) and adds `--max-budget-usd` per run. Reduce frequency of jobs that do not need to be daily. |
| always-loaded files (CLAUDE.md + memory index) > ~10k tokens | `python scripts/audit_context_files.py`, then move rarely-used sections verbatim into separate .md files and leave a 2-line pointer ("read <file> when doing X") plus the few invariants that must never be forgotten. Lossless; saves ~25-30% of a fresh session's per-call cost. |
| many calls woken by background-task notifications | Batch long jobs into one script chain so one completion notification arrives; never poll. |

## 3. Habits while working (cheap, high effect)
- One tool call that does several things beats several tool calls (each call re-reads the whole context).
- Open images only when needed, merge several into one sheet, downscale. Images stay in context for the rest of the session.
- Read large files in slices (offset/limit, grep) instead of whole.
- Delegate bulk reading/searching to a subagent or a cheaper model; keep the main context for decisions.
- Keep CLAUDE.md and memory index short; everything in them is re-read on every call.
- Do not leave a session idle past the cache TTL and then resume it for one small question: the whole context is re-created at the write price.
- Never use `/loop` or self-wakeups in unattended runs.

## 4. Do not
- Do not install guards that read the user's login token without reviewing their code.
- Do not change scheduled tasks or settings without showing the dry run and keeping a backup.
