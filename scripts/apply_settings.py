#!/usr/bin/env python3
"""claude-credit-saver / apply_settings.py
Sets `autoCompactWindow` in ~/.claude/settings.json so long conversations are summarised at N tokens instead of growing to hundreds of thousands.
Dry run by default; a backup (settings.json.bak_credit_saver) is written first."""
import json, os, shutil, argparse, sys
sys.stdout.reconfigure(encoding='utf-8')
ap = argparse.ArgumentParser()
ap.add_argument('--apply', action='store_true')
ap.add_argument('--window', type=int, default=200000)
a = ap.parse_args()
p = os.path.expanduser('~/.claude/settings.json')
s = json.load(open(p, encoding='utf-8')) if os.path.exists(p) else {}
print('current autoCompactWindow:', s.get('autoCompactWindow'), '-> new:', a.window)
if a.apply:
    if os.path.exists(p):
        shutil.copy(p, p + '.bak_credit_saver')
    s['autoCompactWindow'] = a.window
    json.dump(s, open(p, 'w', encoding='utf-8'), indent=2, ensure_ascii=False)
    print('written (backup: settings.json.bak_credit_saver)')
else:
    print('(dry run) add --apply')
