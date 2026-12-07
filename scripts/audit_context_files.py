#!/usr/bin/env python3
"""claude-credit-saver / audit_context_files.py
Lists the files that Claude Code loads into EVERY call (CLAUDE.md files and the memory index), their biggest sections, and an estimate of
what moving rarely-used sections into on-demand .md files would save. Read-only.

Usage: python audit_context_files.py [--tokens-per-char 0.7] [extra paths...]
Defaults: ./CLAUDE.md, ~/.claude/CLAUDE.md, ~/.claude/projects/*/memory/MEMORY.md
Rule of thumb: keep the always-loaded set under ~10k tokens; put workflows/reference in separate files and leave a 2-line pointer
('read <file> when doing X') + the few invariants that must never be forgotten.
"""
import sys, os, glob, re, argparse
sys.stdout.reconfigure(encoding='utf-8')
ap = argparse.ArgumentParser()
ap.add_argument('paths', nargs='*')
ap.add_argument('--tokens-per-char', type=float, default=0.7, help='0.25 for English, ~0.6-0.9 for Korean/Japanese mixed markdown')
a = ap.parse_args()
paths = a.paths or ['CLAUDE.md', os.path.expanduser('~/.claude/CLAUDE.md')] + glob.glob(os.path.expanduser('~/.claude/projects/*/memory/MEMORY.md'))
tot_chars = 0
rows = []
for p in paths:
    if not os.path.isfile(p):
        continue
    t = open(p, encoding='utf-8', errors='replace').read()
    tot_chars += len(t)
    secs = re.split(r'(?m)^(?=## )', t)
    print('\n%s: %d chars ~ %dk tokens' % (p, len(t), len(t) * a.tokens_per_char / 1000))
    for s in sorted(secs, key=len, reverse=True)[:5]:
        print('   %6d chars  %s' % (len(s), s.split('\n', 1)[0][:70]))
        rows.append(len(s))
tok = tot_chars * a.tokens_per_char
print('\nalways-loaded total: %d chars ~ %.0fk tokens (re-read on every call; cache reads weigh ~0.1, cache re-creation ~2)' % (tot_chars, tok / 1000))
target = 10000
if tok > target:
    save = tok - target
    print('moving down to ~%dk tokens would remove ~%.0fk tokens from EVERY call: -%.0f%% of a fresh ~95k-token session\'s per-call context.' % (target // 1000, save / 1000, 100 * save / 95000))
    print('typical effect on total usage in long-session setups: a few percent (conversation growth dominates) - but it is free and lossless.')
else:
    print('already lean.')
