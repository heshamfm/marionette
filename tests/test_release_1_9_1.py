"""Tests for what Marionette 1.9.1 changed.

Run from the repository root:
    python3 tests/test_release_1_9_1.py
Prints one line per check and ends with "bad N of M".
"""
import datetime
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_T = os.path.join(ROOT, 'marionette', 'templates', 'db')
sys.path.insert(0, DB_T)
import mdb  # noqa: E402

res = []


def check(name, cond, info=''):
    res.append((name, bool(cond), str(info)[:400]))


def run(args, cwd=None, env=None):
    p = subprocess.run([sys.executable] + args, capture_output=True, text=True, cwd=cwd, env=env)
    try:
        out = json.loads(p.stdout)
    except ValueError:
        out = p.stdout
    return p.returncode, out, p.stderr


F = tempfile.mkdtemp(prefix='m191_')
for d in ('db', 'outputs', 'view'):
    os.makedirs(os.path.join(F, d))
DB = os.path.join(F, 'db', 'marionette.db')
door, ME, MAR = mdb.init(DB, 'Dana Owner', 'dana@example.com', timezone='UTC')
door.conn.close()
ENV = dict(os.environ, MARIONETTE_DB=DB)
MR = os.path.join(DB_T, 'mrun.py')
CH = os.path.join(F, 'channels.md')
open(CH, 'w').write('# channels\n\n## gmail\nstatus: enabled\n\n## calendar\nstatus: enabled\n')
open(os.path.join(F, 'decisions.md'), 'w').write('')


def mr(*a):
    return run([MR] + list(a), env=ENV, cwd=F)


def gate(r):
    p = subprocess.run([sys.executable, MR, 'gate', '--run', r, '--channels-file', CH],
                       capture_output=True, text=True, env=ENV)
    return p.returncode, p.stdout


check('the programs are release 1.9.1 or later', tuple(map(int, mdb.VERSION.split('.'))) >= (1, 9, 1), mdb.VERSION)

d2 = mdb.Door(DB)
d2.ctx = {'actor': 'program', 'action': 'create', 'run': None, 'evidence_id': None, 'held': None}
d2.conn.execute('BEGIN IMMEDIATE')
for name in ('gmail', 'calendar'):
    cid = d2.new_thing('channel', name)
    d2.conn.execute("INSERT INTO channel(thing_id,connection) VALUES(?,?)", (cid, 'connector'))
d2.conn.execute('COMMIT')
d2.conn.close()

# ---- a channel never opened is not "read in part"
rc, out, _ = mr('run-start', '--kind', 'schedule')
R = str(out['run'])
rc, out, _ = mr('skip', '--run', R, '--channel', 'calendar', '--code', 'partly_read',
                '--text', 'the run started late after two days without runs and went to the forwards first')
check('partly_read is refused when nothing from the channel was recorded in the run',
      rc == 2 and 'partly_read' in str(out), out)
rc, out, _ = mr('skip', '--run', R, '--channel', 'calendar', '--code', 'tool_absent',
                '--text', 'the calendar tool is not in this session')
check('another code with a real reason is still accepted', rc == 0, out)
rc, out, _ = mr('record', '--run', R, '--channel', 'gmail', '--type', 'message', '--external-id', 'g1',
                '--title', 'Ali, a request', '--read', 'partial', '--reason', 'attachment not opened yet')
G1 = str(out['id'])
rc, out, _ = mr('skip', '--run', R, '--channel', 'gmail', '--code', 'partly_read',
                '--text', 'one message read without its attachment, which is named')
check('partly_read is accepted once part of the channel was read in this run', rc == 0, out)
rc, txt = gate(R)
check('the gate does not call a channel read in part "not opened" when part of it was read',
      'not opened' not in txt and 'لم تُفتح' not in txt, txt)

# the gate itself, for a skip written before 1.9.1 or by another route
d3 = mdb.Door(DB)
d3.do('note_skip', 'claude', int(R), params={'channel': 'calendar', 'code': 'partly_read', 'text': 'not opened'}, run=int(R))
d3.conn.close()
rc, txt = gate(R)
check('the gate names a channel recorded as read in part but never opened as a violation',
      rc == 1 and ('was not opened' in txt or 'لم تُفتح' in txt), txt)

# ---- a source waiting a week without a verdict is a violation
c = sqlite3.connect(DB)
old = (datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) - datetime.timedelta(days=8)).strftime('%Y-%m-%d %H:%M:%S')
c.execute('UPDATE thing SET created_at=? WHERE id=?', (old, int(G1)))
c.commit()
c.close()
rc, txt = gate(R)
check('a source read in part 8 days ago and never decided is a violation in the gate',
      rc == 1 and ('more than 7 days' in txt or '7 أيام' in txt) and G1 in txt, txt)
rc, out, _ = mr('unreadable', '--run', R, '--source', G1,
                '--reason', 'the attachment was deleted by the sender and the thread no longer shows it')
rc, txt = gate(R)
check('closed as unreadable, it is no longer a week-old violation', not re.search(r'7 days[^\n]*' + G1, txt), txt)

# ---- a time written as already done is never later than the clock
now = mdb.local_now('UTC')
later = (datetime.datetime.strptime(now, '%Y-%m-%d %H:%M:%S') + datetime.timedelta(minutes=30)).strftime('%H:%M')
earlier = (datetime.datetime.strptime(now, '%Y-%m-%d %H:%M:%S') - datetime.timedelta(minutes=5)).strftime('%H:%M')
if later > now[11:16]:   # not across midnight
    rc, out, _ = mr('status', '--out', os.path.join(F, 'view', 'status.md'),
                    '--live-check', f'{now[:10]} {later}: drafts listed, sent mail checked')
    check('status refuses a live check timed after the clock', rc == 2 and 'later than now' in str(out), out)
else:
    check('status refuses a live check timed after the clock (skipped across midnight)', True)
rc, out, _ = mr('status', '--out', os.path.join(F, 'view', 'status.md'),
                '--live-check', f'{now[:10]} {earlier}: drafts listed, sent mail checked')
check('status accepts a live check timed before the clock', rc == 0, out)
rc, out, _ = mr('status', '--out', os.path.join(F, 'view', 'status.md'),
                '--live-check', '2020-01-01 23:59: an old check named by its own date')
check('a time on another day is not compared with today', rc == 0, out)

# ---- run-end gives the clock
rc, out, _ = mr('run-start', '--kind', 'session')
R2 = str(out['run'])
rc, out, _ = mr('run-end', '--run', R2)
check('run-end prints when the run started and ended, from the clock',
      rc == 0 and re.match(r'^\d{4}-\d\d-\d\d \d\d:\d\d$', out.get('ended', '')) and out.get('started'), out)

# ---- the panel data names its release, and the page warns when it differs
rc, out, _ = mr('panel-data', '--out', os.path.join(F, 'view', 'panel_data.json'))
pd = json.load(open(os.path.join(F, 'view', 'panel_data.json'), encoding='utf-8'))
check('panel-data writes the release of the programs', pd.get('release') == mdb.VERSION, pd.get('release'))
page = open(os.path.join(ROOT, 'marionette', 'templates', 'panel', 'panel.html'), encoding='utf-8').read()
m = re.search(r'const PAGE_RELEASE = "([^"]+)"', page)
check('the panel page carries its release, equal to the programs', m and m.group(1) == mdb.VERSION, m and m.group(1))
check('the page warns in both languages when the releases differ', page.count('oldPage:') == 2 and 'L.oldPage(' in page)

# ---- the upgrade names what it cannot do itself
sys.path.insert(0, DB_T)
import upgrade  # noqa: E402
check('1.9.1 follows 1.9 in the releases the upgrade knows',
      upgrade.RELEASES[upgrade.RELEASES.index('1.9') + 1] == '1.9.1' and '1.9' in upgrade.PUBLISHED)
json.dump({'panel': {'url': 'https://claude.ai/artifact/x'}}, open(os.path.join(F, 'state.json'), 'w'))
os.makedirs(os.path.join(F, 'tools'), exist_ok=True)
for n in ('db_usage.md',):
    open(os.path.join(F, 'tools', n), 'w').write('x')
u = upgrade.Upgrade(F)
steps = u.after_steps()
check('the upgrade report names publishing the panel page and giving the skill',
      any('panel page' in s for s in steps) and any('skill' in s for s in steps), steps)

# ---- the skill: a session does what was handed to Marionette first
skill = open(os.path.join(ROOT, 'marionette', 'SKILL.md'), encoding='utf-8').read()
check('the skill tells a session to work before reporting', 'work before reporting' in skill)
check('the skill tells a session to do what the panel handed over in that same session',
      'then does what they hand to Marionette in that same session' in skill)
check('the skill names the after_upgrade steps', 'after_upgrade' in skill)
check('the skill still says what 1.9.1 changed', '1.9.1:' in skill)

bad = [r for r in res if not r[1]]
for n, ok, info in res:
    print((' - ' if ok else ' X ') + n + ('' if ok else ' => ' + info))
print(f'bad {len(bad)} of {len(res)}')
sys.exit(1 if bad else 0)
