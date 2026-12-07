#!/usr/bin/env python3
"""claude-credit-saver / analyze.py
Where do my Claude Code credits go? Reads ONLY local session logs (~/.claude/projects/**/*.jsonl).
No network, no login token.

Weighted unit = input + 0.1*cache_read + W_CC*cache_creation + 5*output   (relative to one base input token).
The weights mirror the public API price ratios. How the subscription usage limit weights these token
types is NOT documented, so read the results as relative shares, not exact quota percentages.

Usage:  python analyze.py [--hours 24] [--cap 200000] [--wcc 2.0] [--projects-dir DIR]
"""
import os, sys, glob, json, math, argparse, datetime
sys.stdout.reconfigure(encoding='utf-8')

ap = argparse.ArgumentParser()
ap.add_argument('--hours', type=float, default=0, help='only calls in the last N hours (0 = all time)')
ap.add_argument('--cap', type=int, default=200000, help='simulated auto-compact window (tokens)')
ap.add_argument('--wcc', type=float, default=2.0, help='cache-creation weight (1h TTL ~2.0, 5m TTL ~1.25)')
ap.add_argument('--projects-dir', default=os.path.expanduser('~/.claude/projects'))
a = ap.parse_args()
W_OUT, W_CR = 5.0, 0.1


def units(c):
    return c['i'] + W_CR * c['cr'] + a.wcc * c['cc'] + W_OUT * c['out']


def title_of(s):
    """first user message -> short readable label"""
    t = s
    if s.startswith('[{'):
        try:
            t = ' '.join(x.get('text', '') for x in json.loads(s) if isinstance(x, dict) and x.get('type') == 'text')
        except Exception:
            pass
    return ' '.join(t.split())[:50]


def load():
    sessions = {}
    for f in glob.glob(os.path.join(a.projects_dir, '*', '*.jsonl')):
        calls, first, entry, wake = [], None, None, False
        for ln in open(f, encoding='utf-8', errors='replace'):
            try:
                o = json.loads(ln)
            except Exception:
                continue
            m = o.get('message') if isinstance(o.get('message'), dict) else {}
            if o.get('type') == 'user':
                c = m.get('content')
                s = c if isinstance(c, str) else json.dumps(c, ensure_ascii=False)
                if first is None:
                    first, entry = s, o.get('entrypoint')
                wake = ('task-notification' in s[:400]) or ('SYSTEM NOTIFICATION' in s[:400])
            u = m.get('usage')
            if u and o.get('timestamp'):
                t = datetime.datetime.fromisoformat(o['timestamp'].replace('Z', '+00:00'))
                calls.append(dict(t=t, i=u.get('input_tokens', 0), cr=u.get('cache_read_input_tokens', 0),
                                  cc=u.get('cache_creation_input_tokens', 0), out=u.get('output_tokens', 0), wake=wake))
                wake = False
        if calls:
            fs = first or ''
            sched =('<command-message>' in fs[:300]) or entry == 'sdk-cli'   # headless `claude -p` / slash-command runs
            sessions[f] = dict(calls=calls, sched=sched, first=title_of(fs))
    return sessions


S = load()
if a.hours:
    cut = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=a.hours)
    for k in S:
        S[k]['calls'] = [c for c in S[k]['calls'] if c['t'] >= cut]
    S = {k: v for k, v in S.items() if v['calls']}
allc = [c for v in S.values() for c in v['calls']]
if not allc:
    sys.exit('no calls found')
T = sum(units(c) for c in allc)

print('# claude-credit-saver report (%s)' % ('last %gh' % a.hours if a.hours else 'all time'))
print('calls: %d | sessions: %d | total weighted units: %.1fM (cache_read x0.1, cache_creation x%.2f, output x5)'
      % (len(allc), len(S), T / 1e6, a.wcc))

comp = dict(cache_read=sum(W_CR * c['cr'] for c in allc), cache_creation=sum(a.wcc * c['cc'] for c in allc),
            output=sum(W_OUT * c['out'] for c in allc), input=sum(c['i'] for c in allc))
print('\n## 1. Where the units go')
for k, v in comp.items():
    print('  %-15s %5.1f%%' % (k, 100 * v / T))

sch = sum(units(c) for v in S.values() if v['sched'] for c in v['calls'])
sc = sum(len(v['calls']) for v in S.values() if v['sched'])
wk = [c for v in S.values() for c in v['calls'] if c['wake']]
wku = sum(units(c) for c in wk)
print('\n## 2. Headless / scheduled runs vs interactive')
print('  headless or slash-command sessions: %d calls, %.1fM units = %.1f%%' % (sc, sch / 1e6, 100 * sch / T))
print('  calls woken by background-task notifications: %d (%.1f%% of units)' % (len(wk), 100 * wku / T))

print('\n## 3. Interactive sessions (largest first)')
inter = sorted([(sum(units(c) for c in v['calls']), k, v) for k, v in S.items() if not v['sched']], key=lambda x: -x[0])[:6]
tb = tc = tf = 0.0
for un, k, v in inter:
    cs = v['calls']
    ctx = [c['i'] + c['cr'] + c['cc'] for c in cs]
    avg = sum(ctx) // len(ctx)
    over = 100 * sum(1 for x in ctx if x > a.cap) / len(ctx)
    capped, newtok = 0.0, 0
    for c in cs:
        x = c['i'] + c['cr'] + c['cc']
        ov = max(0, x - a.cap)
        capped += units(dict(c, cr=max(0, c['cr'] - ov)))
        newtok += c['cc']
    capped += math.ceil(newtok / 150000) * (a.cap * W_CR + 8000 * W_OUT + 30000 * a.wcc)   # compaction overhead (approx.)
    base = sorted(ctx)[min(2, len(ctx) - 1)]                                                 # ~first-call context of a fresh session
    fresh = sum(c['i'] + W_CR * base + a.wcc * c['cc'] + W_OUT * c['out'] for c in cs)
    tb, tc, tf = tb + un, tc + capped, tf + fresh
    print('  %-50s calls %5d | avg ctx %4dk | calls>cap %3d%% | %6.1fM units | cap sim %+4.0f%% | fresh-session bound %+4.0f%%'
          % (v['first'][:50], len(cs), avg // 1000, over, un / 1e6, -100 * (1 - capped / un), -100 * (1 - fresh / un)))

print('\n## 4. What would help (simulated on YOUR logs)')
if tb:
    print('  - auto-compact window %dk (settings key autoCompactWindow): %.0f%% fewer units in the sessions above (compaction overhead included)'
          % (a.cap // 1000, 100 * (1 - tc / tb)))
    print('  - a fresh session per task (UPPER bound, assumes a baseline context): %.0f%%' % (100 * (1 - tf / tb)))
if sch / T > 0.15:
    print('  - headless runs are %.0f%% of usage: run scripts/harden_scheduled_tasks.py (no boot catch-up, per-run budget cap) and cut frequency of jobs you do not need daily'
          % (100 * sch / T))
if wk and wku / T > 0.05:
    print('  - background-task wakeups cost %.0f%%: batch long jobs into one script so you get one notification' % (100 * wku / T))
print('  - rule of thumb: cache reads are %.0f%% of the total. Cost ~ context size x number of calls, so shorter sessions beat every other trick.'
      % (100 * comp['cache_read'] / T))
