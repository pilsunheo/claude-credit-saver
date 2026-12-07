#!/usr/bin/env python3
"""claude-credit-saver / harden_scheduled_tasks.py  (Windows Task Scheduler)

Finds scheduled tasks that run `claude -p ...` and, with --apply,
  1. turns off "run missed task as soon as possible" (StartWhenAvailable), so that a reboot does not fire every
     missed job at once (this is what burns a 5-hour window right after you switch the PC on);
  2. appends `--max-budget-usd N` as a per-run safety cap (a client-side estimate, NOT your subscription limit).
Dry run by default. A JSON backup of the old settings is written before any change.
"""
import sys, json, subprocess, argparse, os, datetime
sys.stdout.reconfigure(encoding='utf-8')
ap = argparse.ArgumentParser()
ap.add_argument('--apply', action='store_true')
ap.add_argument('--budget', type=float, default=12.0, help='per-run cap in USD (default 12)')
ap.add_argument('--keep-catchup', action='store_true', help='do not touch StartWhenAvailable')
a = ap.parse_args()
if os.name != 'nt':
    sys.exit('Windows only. On Linux/macOS use cron (it does not catch up missed runs) and add --max-budget-usd to your `claude -p` commands.')


def ps(cmd):
    cmd = '[Console]::OutputEncoding=[System.Text.Encoding]::UTF8; ' + cmd      # non-English Windows consoles default to a legacy code page
    r = subprocess.run(['powershell', '-NoProfile', '-Command', cmd], capture_output=True, text=True, encoding='utf-8', errors='replace')
    return (r.stdout or '').strip()


LIST = ("Get-ScheduledTask | ForEach-Object { $x=$_.Actions | Select-Object -First 1; "
        "[pscustomobject]@{Name=$_.TaskName;Exec=$x.Execute;Args=$x.Arguments;Catch=[bool]$_.Settings.StartWhenAvailable} } | ConvertTo-Json -Compress")
out = ps(LIST)
tasks = json.loads(out) if out else []
tasks = tasks if isinstance(tasks, list) else [tasks]
hits = [t for t in tasks if t.get('Exec') and 'claude' in t['Exec'].lower() and ' -p' in (' ' + (t.get('Args') or ''))]
print('scheduled tasks running `claude -p`: %d' % len(hits))
for t in hits:
    print('  %-34s catch-up=%s budget-flag=%s\n    %s %s' % (t['Name'], t['Catch'], 'max-budget-usd' in (t['Args'] or ''), t['Exec'], t['Args']))
if not a.apply:
    print('\n(dry run) re-run with --apply to change them. A backup is written first.')
    sys.exit()

bk = os.path.expanduser('~/.claude/credit-saver-backup-%s.json' % datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
json.dump(hits, open(bk, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print('backup written:', bk)
for t in hits:
    name = t['Name'].replace("'", "''")
    cmds = []
    if not a.keep_catchup:
        cmds.append("$t=Get-ScheduledTask -TaskName '%s'; $s=$t.Settings; $s.StartWhenAvailable=$false; Set-ScheduledTask -TaskName '%s' -Settings $s | Out-Null" % (name, name))
    if 'max-budget-usd' not in (t.get('Args') or ''):
        cmds.append("$x=(Get-ScheduledTask -TaskName '%s').Actions[0]; $x.Arguments=$x.Arguments + ' --max-budget-usd %g'; Set-ScheduledTask -TaskName '%s' -Action $x | Out-Null" % (name, a.budget, name))
    if cmds:
        ps('; '.join(cmds))
        print('updated:', t['Name'])
