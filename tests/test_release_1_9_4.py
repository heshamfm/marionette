"""Tests for what Marionette 1.9.4 changed.

Run from the repository root:
    python3 tests/test_release_1_9_4.py
The upgrade part rebuilds a real 1.9.3 installation from the tag v1.9.3 (or its commit c58aea2), so it needs the git history.
Prints one line per check and ends with "bad N of M".
"""
import datetime
import json
import os
import re
import shutil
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
    res.append((name, bool(cond), str(info)[:500]))


def run(args, cwd=None, env=None):
    p = subprocess.run([sys.executable] + args, capture_output=True, text=True, cwd=cwd, env=env)
    try:
        out = json.loads(p.stdout)
    except ValueError:
        out = p.stdout
    return p.returncode, out, p.stderr


def read(*p):
    with open(os.path.join(ROOT, *p), encoding='utf-8') as f:
        return f.read()


F = tempfile.mkdtemp(prefix='m194_')
for d in ('db', 'outputs', 'view', 'sessions'):
    os.makedirs(os.path.join(F, d))
DB = os.path.join(F, 'db', 'marionette.db')
door, ME, MAR = mdb.init(DB, 'Dana Owner', 'dana@example.com', timezone='UTC')
door.conn.close()
ENV = dict(os.environ, MARIONETTE_DB=DB)
MR = os.path.join(DB_T, 'mrun.py')
CH = os.path.join(F, 'channels.md')
open(CH, 'w').write('# channels\n')
open(os.path.join(F, 'decisions.md'), 'w').write('')
PANEL = os.path.join(F, 'view', 'panel_data.json')


def mr(*a):
    return run([MR] + [str(x) for x in a], env=ENV, cwd=F)


def gate(r):
    p = subprocess.run([sys.executable, MR, 'gate', '--run', str(r), '--channels-file', CH],
                       capture_output=True, text=True, env=ENV)
    return p.returncode, p.stdout


def day(n):
    return (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=n)).strftime('%Y-%m-%d')


# ---- one release number everywhere
V = mdb.VERSION
check('README.md names the release of the programs', f'\nVersion {V}, ' in read('README.md'), V)
check('the skill names the release of the programs', f'Skill version {V}, ' in read('marionette', 'SKILL.md'))
check('the panel page names the release of the programs',
      f'const PAGE_RELEASE = "{V}"' in read('marionette', 'templates', 'panel', 'panel.html'))
check('db_usage.md names the release of the programs', f'version {V}.' in read('marionette', 'templates', 'db', 'db_usage.md'))
check('the newest entry of the change log is the release of the programs',
      re.search(r'(?m)^## (\S+)', read('CHANGELOG.md')).group(1) == V)
import upgrade  # noqa: E402
check('the upgrade knows this release last, and the hashes of the one before',
      upgrade.RELEASES[-1] == V and upgrade.RELEASES[-2] in upgrade.PUBLISHED, upgrade.RELEASES[-2:])

# ---- a session as the source of the owner's words
rc, out, _ = mr('run-start', '--kind', 'session')
RS = out['run']
d = mdb.Door(DB)
has = d.one("SELECT 1 FROM channel c JOIN thing t ON t.id=c.thing_id WHERE t.title='Claude sessions'")
d.ctx = {'actor': 'program', 'action': 'create', 'run': None, 'evidence_id': None, 'held': None}
d.conn.execute('BEGIN IMMEDIATE')
for name in ('gmail',) + (() if has else ('Claude sessions',)):
    cid = d.new_thing('channel', name)
    d.conn.execute('INSERT INTO channel(thing_id,connection) VALUES(?,?)', (cid, 'connector'))
d.conn.execute('COMMIT')
d.conn.close()
rc, out, err = mr('record', '--run', RS, '--channel', 'Claude sessions', '--type', 'session', '--external-id',
                  'sessions/s1.md', '--title', 'Dana: jobs', '--read', 'full')
S = out['id']
rc, out, err = mr('record', '--run', RS, '--channel', 'gmail', '--type', 'message', '--external-id', 'g1',
                  '--title', 'Ali: news', '--read', 'full')
G = out['id']
rc, out, err = mr('record', '--run', RS, '--channel', 'gmail', '--type', 'message', '--external-id', 'g2',
                  '--title', 'Omar: other news', '--read', 'full')
G2 = out['id']
for x in (G, G2):
    mr('verdict', '--run', RS, '--source', x, '--verdict', 'ignored', '--reason', 'newsletter: read, only for this test')
rc, out, err = mr('party', '--run', RS, '--name', 'Ali Example', '--email', 'ali@example.org', '--source', G,
                  '--quote', 'Ali Example')
ALI = out['id']


def item(title, src=G, holder='me', type='for_info', details=None, more=()):
    det = details or {'what_happened': 'Something happened.', 'why_it_matters': 'Good to know.'}
    return mr('new-item', '--run', RS, '--type', type, '--title', title, '--holder', holder, '--next-check', day(3),
              '--details', json.dumps(det), '--source', src, '--quote', 'the news', *more)



# ---- 1. a scheduled run that stopped half way is named by the next one
rc, out, _ = mr('run-start', '--kind', 'schedule')
CUT = out['run']
check('with nothing interrupted, run-start says nothing of it', 'interrupted_runs' not in out, out)
rc, out, _ = mr('record', '--run', CUT, '--channel', 'gmail', '--type', 'message', '--external-id', 'cut1',
                '--title', 'Ali: before the stop', '--read', 'full')
mr('verdict', '--run', CUT, '--source', out['id'], '--verdict', 'ignored', '--reason', 'newsletter: only for this test')
c = sqlite3.connect(DB)      # three hours pass with no write
back = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=3)).strftime('%Y-%m-%d %H:%M:%S')
for (trg, sql) in c.execute("SELECT name, sql FROM sqlite_master WHERE type='trigger' AND tbl_name='audit'").fetchall():
    c.execute(f'DROP TRIGGER {trg}')
c.execute('UPDATE audit SET at=? WHERE run_id=? OR thing_id=?', (back, CUT, CUT))
c.execute('UPDATE run SET started=? WHERE thing_id=?', (back, CUT))
c.commit()
c.close()
rc, out, _ = mr('run-start', '--kind', 'schedule')
N1 = out['run']
cut = out.get('interrupted_runs') or []
check('run-start names the interrupted run, its start and what it had recorded',
      len(cut) == 1 and back[:16] in cut[0] and 'Sources recorded: 1;' in cut[0] and out.get('interrupted_rule'), out)
rc, g = gate(N1)
check('the end-of-run check prints it right under its first line', back[:16] in g.splitlines()[1]
      and 'stopped before it finished' in g.splitlines()[1], g[:500])
check('an interrupted run is news for the owner, not a violation of this run', 'VIOLATION' not in g, g)
mr('run-end', '--run', N1)
rc, out, _ = mr('run-start', '--kind', 'schedule')
N2 = out['run']
check('the run after that one does not say it again', 'interrupted_runs' not in out
      and 'stopped before' not in gate(N2)[1], out)
rc, g = gate(RS)
check('a session is not told of it', 'stopped before' not in g, g[:300])

# ---- 2. spam that left its place before it could be marked
rc, out, _ = mr('record', '--run', N2, '--channel', 'gmail', '--type', 'message', '--external-id', 'sp1',
                '--title', 'POS offer held in a group', '--read', 'full')
SP = out['id']
rc, out, _ = mr('verdict', '--run', N2, '--source', SP, '--verdict', 'ignored', '--reason',
                'spam_gone:sells to us:Google Groups:not in any queue on 28 December')
check('spam_gone is refused for a source that was never spam_unmarked', rc == 2 and 'spam_unmarked' in str(out), out)
mr('verdict', '--run', N2, '--source', SP, '--verdict', 'ignored', '--reason',
   'spam_unmarked:sells to us:Google Groups:the button did not answer')
check('until then the check lists it', f'[{SP}]' in gate(N2)[1])
rc, out, _ = mr('verdict', '--run', N2, '--source', SP, '--verdict', 'ignored', '--reason', 'spam_gone:sells to us')
check('spam_gone without its place and where it was looked for is refused', rc == 2, out)
rc, out, _ = mr('verdict', '--run', N2, '--source', SP, '--verdict', 'ignored', '--reason',
                'spam_gone:sells to us:Google Groups:not in any of the queues on 28 December')
g = gate(N2)[1]
check('with them it is accepted, named once under its code, and no longer waits to be marked',
      rc == 0 and f'[{SP}]' not in g and '- spam_gone (1)' in g, (out, g[:800]))
mr('run-end', '--run', N2)
rc, out, _ = mr('run-start', '--kind', 'schedule')
N3 = out['run']
check('the next run does not hear of it', 'POS offer' not in gate(N3)[1])
mr('run-end', '--run', N3)

# ---- 3. the panel's tools carry the names sessions have
for path in (('marionette', 'SKILL.md'), ('marionette', 'templates', 'setup.md'),
             ('marionette', 'templates', 'db', 'db_usage.md')):
    check(f'{path[-1]} names the panel tools by both names', 'ArtifactData' in read(*path)
          and 'mcp__claude-artifacts__db_query' in read(*path))
check('no place names ArtifactData alone', all('mcp__claude-artifacts__' in ln for p in (
    ('marionette', 'SKILL.md'), ('marionette', 'templates', 'setup.md')) for ln in read(*p).splitlines()
    if 'ArtifactData' in ln))

# ---- 4. a new session starts the way state.json says
rc, out, _ = item('Prepare the budget for 2027', holder='me', type='commitment', details={'text': 'Budget.'},
                  more=('--promised-by', 'me'))
IT = out['id']


def press(bid):
    bf, rf = os.path.join(F, bid + '.json'), os.path.join(F, bid + '_r.json')
    json.dump({'batches': [{'id': bid, 'submitted_at': '2026-12-30 09:00', 'lines': [
        {'item': IT, 'action': 'new_session', 'reason': ''}]}]}, open(bf, 'w'))
    mr('apply-panel', '--run', RS, '--file', bf, '--out', rf)
    fu = json.load(open(rf))[bid]['lines'][0]['follow_up']
    c = sqlite3.connect(DB)
    d = json.loads(c.execute('SELECT details FROM followup WHERE thing_id=?', (fu,)).fetchone()[0])
    c.close()
    return d['text'], open(os.path.join(F, d['session_prompt']), encoding='utf-8').read()


text, prompt = press('b20261230T0900aaa1')
check('without the setting a scheduled task starts it, as before', 'requires_local_device' in text
      and 'Marionette skill' in prompt, (text, prompt[-500:]))
json.dump({'new_session': 'browser'}, open(os.path.join(F, 'state.json'), 'w'))
text, prompt = press('b20261230T0905aaa2')
check('with it, the run opens the session in the owner\'s browser', 'https://claude.ai/new' in text
      and 'requires_local_device' not in text, text)
check('the prompt needs no file on the computer, carries the limits and names the result draft',
      'cannot read files' in prompt and 'never send, forward or reply' in prompt and f'"Marionette {IT}: result"' in prompt
      and 'Marionette skill' not in prompt, prompt[-900:])
check('every text exists in both languages', set(__import__('mrun').TEXT['en']) == set(__import__('mrun').TEXT['ar']))

# ---- the upgrade of a real 1.9.3 installation, and its undo
ref = None
for r_ in ('v1.9.3', 'c58aea2'):
    if subprocess.run(['git', '-C', ROOT, 'rev-parse', '-q', '--verify', r_ + '^{commit}'], capture_output=True).returncode == 0:
        ref = r_
        break
if ref:
    old = tempfile.mkdtemp(prefix='m193src_')
    tar = subprocess.run(['git', '-C', ROOT, 'archive', ref, 'marionette/templates/db'], capture_output=True).stdout
    subprocess.run(['tar', 'x', '-C', old], input=tar)
    src = os.path.join(old, 'marionette', 'templates', 'db')
    I = tempfile.mkdtemp(prefix='m193inst_')
    for x in ('tools', 'db', 'archive', 'view'):
        os.makedirs(os.path.join(I, x))
    for n in os.listdir(src):
        if os.path.isfile(os.path.join(src, n)):
            shutil.copy(os.path.join(src, n), os.path.join(I, 'tools', n))
    for n in os.listdir(os.path.join(src, 'doors')):
        shutil.copy(os.path.join(src, 'doors', n), os.path.join(I, 'tools', n))
    IDB = os.path.join(I, 'db', 'marionette.db')
    code = f"import sys;sys.path.insert(0,{src!r});import mdb;mdb.init({IDB!r},'Dana','dana@example.com',timezone='UTC')"
    subprocess.run([sys.executable, '-c', code], check=True)
    json.dump({}, open(os.path.join(I, 'state.json'), 'w'))
    c = sqlite3.connect(IDB)
    n0 = c.execute('SELECT count(*) FROM action_rule').fetchone()[0]
    v0 = c.execute("SELECT value FROM meta WHERE key='marionette_version'").fetchone()[0]
    c.close()
    UP = os.path.join(DB_T, 'upgrade.py')
    rc, out, err = run([UP, '--followup', I, '--check'])
    acts = {f['file']: f['action'] for f in out['files']}
    check('the check reads 1.9.3 and replaces only what changed', rc == 0 and out['installed'] == '1.9.3' == v0
          and 'keep_changed' not in acts.values() and acts['mrun.py'] == 'replace' and acts['mdb.py'] == 'replace'
          and acts['migrate.py'] == 'current', (out, err))
    rc, out, err = run([UP, '--followup', I, '--apply'])
    c = sqlite3.connect(IDB)
    n1 = c.execute('SELECT count(*) FROM action_rule').fetchone()[0]
    v1 = c.execute("SELECT value FROM meta WHERE key='marionette_version'").fetchone()[0]
    c.close()
    check('the upgrade applies, with no permission line added', rc == 0 and out.get('applied') and v1 == V and n1 == n0,
          (n0, n1, out, err))
    rc, out, err = run([UP, '--followup', I, '--undo'])
    check('undo puts the programs back', rc == 0 and open(os.path.join(I, 'tools', 'mrun.py'), 'rb').read()
          == open(os.path.join(src, 'mrun.py'), 'rb').read(), (out, err))
else:
    check('the 1.9.3 release is in the git history', False, 'no v1.9.3 tag and no commit c58aea2')

bad = [r for r in res if not r[1]]
for n, ok, info in res:
    print((' - ' if ok else ' X ') + n + ('' if ok else ' => ' + info))
print(f'bad {len(bad)} of {len(res)}')
sys.exit(1 if bad else 0)
