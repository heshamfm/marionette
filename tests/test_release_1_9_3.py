"""Tests for what Marionette 1.9.3 changed.

Run from the repository root:
    python3 tests/test_release_1_9_3.py
The upgrade part rebuilds a real 1.9.2 installation from the tag v1.9.2 (or its commit 735a2bd), so it needs the git history.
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


F = tempfile.mkdtemp(prefix='m193_')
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



# two versions of one promise, from two sources, with the same counterparty
rc, out, _ = mr('new-item', '--run', RS, '--type', 'commitment', '--title', 'Ali sends the signed contract for the warehouse project',
                '--holder', ALI, '--promised-by', ALI, '--next-check', day(3), '--details',
                json.dumps({'text': 'Ali promised the signed warehouse contract.'}), '--source', G, '--quote', 'the news')
A = out['id']
rc, out, _ = mr('new-item', '--run', RS, '--type', 'commitment', '--title', 'Warehouse project: Ali to return the contract signed this week',
                '--holder', ALI, '--promised-by', ALI, '--next-check', day(3), '--details',
                json.dumps({'text': 'Contract signed for the warehouse, Ali.'}), '--source', G2, '--quote', 'other news')
B = out['id']
rc, out, _ = mr('new-item', '--run', RS, '--type', 'commitment', '--title', 'Prepare the budget for 2027',
                '--holder', 'me', '--promised-by', 'me', '--next-check', day(3), '--details',
                json.dumps({'text': 'Budget for next year.'}), '--source', G2, '--quote', 'other news')
OTHER = out['id']
rc, out, _ = mr('act', '--run', RS, '--item', B, '--action', 'merge', '--params', json.dumps({'into': A}),
                '--source', G2, '--quote', 'other news')
check('before the owner marks it, Claude still cannot merge items from two sources', rc == 2, out)

bf = os.path.join(F, 'batch.json')
json.dump({'batches': [{'id': 'b20261228T0900dup1', 'submitted_at': '2026-12-28 09:00', 'lines': [
    {'item': B, 'action': 'duplicate', 'reason': ''},
    {'item': OTHER, 'action': 'new_session', 'reason': ''},
    {'item': A, 'action': 'new_session', 'reason': 'Draft a reminder to Ali in English.'},
]}]}, open(bf, 'w'))
rc, out, err = mr('apply-panel', '--run', RS, '--file', bf, '--out', os.path.join(F, 'r1.json'))
L = json.load(open(os.path.join(F, 'r1.json')))['b20261228T0900dup1']['lines']
check('the three lines are applied, with no text needed', [x['ok'] for x in L] == [True] * 3, (L, err))
c = sqlite3.connect(DB)
c.row_factory = sqlite3.Row
def det(i):
    return json.loads(c.execute('SELECT details FROM followup WHERE thing_id=?', (i,)).fetchone()[0])
def title(i):
    return c.execute('SELECT title FROM thing WHERE id=?', (i,)).fetchone()[0]
def status(i):
    return c.execute('SELECT status FROM followup WHERE thing_id=?', (i,)).fetchone()[0]
fu_dup = L[0].get('follow_up')
check('"duplicate" opens an item for Marionette that names the item and says how to find its twin',
      fu_dup and det(fu_dup)['follow_kind'] == 'dup' and 'duplicates --item' in det(fu_dup)['text']
      and title(fu_dup).startswith('[duplicate] '), (fu_dup, fu_dup and det(fu_dup)))
check('the item marked stays open until the run merges it', status(B) == 'open', status(B))
c.close()
rc, out, _ = mr('duplicates', '--item', B)
ids = [x['id'] for x in out.get('candidates', [])]
check('mrun.py duplicates finds the twin first, and not the unrelated item', ids[:1] == [A] and OTHER not in ids, out)
rc, out, _ = mr('story', '--run', RS, '--item', A, '--source', G2, '--quote', 'other news')
rc, out, _ = mr('act', '--run', RS, '--item', B, '--action', 'merge', '--params', json.dumps({'into': A}),
                '--source', L and json.load(open(os.path.join(F, 'r1.json')))['b20261228T0900dup1']['source'],
                '--quote', 'On the panel: a duplicate')
check('once the owner marked it, Claude merges items from two sources', rc == 0, out)
c = sqlite3.connect(DB)
check('the marked item is closed as merged, linked to the one kept',
      c.execute('SELECT close_reason FROM followup WHERE thing_id=?', (B,)).fetchone()[0] == 'merged'
      and c.execute("SELECT 1 FROM link WHERE from_id=? AND to_id=? AND role='merged_into'", (B, A)).fetchone())
c.close()
mr('act', '--run', RS, '--item', fu_dup, '--action', 'complete', '--params', json.dumps({'close_reason': 'done'}),
   '--source', G2, '--quote', 'other news')
rc, out, _ = mr('record', '--run', RS, '--channel', 'gmail', '--type', 'message', '--external-id', 'g3',
                '--title', 'Ali: drawings', '--read', 'full')
G3 = out['id']
rc, out, _ = mr('new-item', '--run', RS, '--type', 'commitment', '--title', 'Ali sends the warehouse drawings',
                '--holder', ALI, '--promised-by', ALI, '--next-check', day(3), '--details',
                json.dumps({'text': 'Drawings.'}), '--source', G3, '--quote', 'the drawings')
D2 = out['id']
rc, out, _ = mr('act', '--run', RS, '--item', D2, '--action', 'merge', '--params', json.dumps({'into': A}),
                '--source', G3, '--quote', 'the drawings')
check('when the duplicate item is done, the 1.9.2 rule is back (same source only)', rc == 2, out)

c = sqlite3.connect(DB)
c.row_factory = sqlite3.Row
fu_none, fu_ask = L[1].get('follow_up'), L[2].get('follow_up')
p_none = open(os.path.join(F, det(fu_none)['session_prompt']), encoding='utf-8').read()
p_ask = open(os.path.join(F, det(fu_ask)['session_prompt']), encoding='utf-8').read()
check('"new session" opens an item for Marionette that says how to start the session',
      det(fu_none)['follow_kind'] == 'new_session' and 'create_trigger' in det(fu_none)['text']
      and title(fu_none).startswith('[new session] '), det(fu_none))
check('with no remark, the prompt tells the session to decide the next step itself',
      'Decide yourself' in p_none and 'Prepare the budget for 2027' in p_none, p_none[-600:])
check('with a remark, the prompt carries the owner\'s words', 'Draft a reminder to Ali in English.' in p_ask
      and 'Decide yourself' not in p_ask, p_ask[-600:])
check('the prompt carries the rules the session works by', 'hard limits' in p_none and 'Marionette skill' in p_none)
check('the item itself stays open, with its holder', status(OTHER) == 'open', status(OTHER))
c.close()
pd = os.path.join(F, 'pd.json')
rc, out, _ = mr('panel-data', '--out', pd)
pdj = json.load(open(pd, encoding='utf-8'))
check('the panel lists the new session prompts with their copy button', any(
    str(OTHER) == str(x.get('item')) for x in pdj.get('session_prompts', [])), [x.get('item') for x in pdj.get('session_prompts', [])])
page = read('marionette', 'templates', 'panel', 'panel.html')
check('the panel page offers both buttons in English and Arabic', page.count('duplicate:') >= 2
      and page.count('new_session:') >= 4 and '"duplicate","note"' in page and 'دمج' not in page.split('LBL')[0])

# ---- the upgrade of a real 1.9.2 installation, and its undo
ref = None
for r_ in ('v1.9.2', '735a2bd'):
    if subprocess.run(['git', '-C', ROOT, 'rev-parse', '-q', '--verify', r_ + '^{commit}'], capture_output=True).returncode == 0:
        ref = r_
        break
if ref:
    old = tempfile.mkdtemp(prefix='m192src_')
    tar = subprocess.run(['git', '-C', ROOT, 'archive', ref, 'marionette/templates/db'], capture_output=True).stdout
    subprocess.run(['tar', 'x', '-C', old], input=tar)
    src = os.path.join(old, 'marionette', 'templates', 'db')
    I = tempfile.mkdtemp(prefix='m192inst_')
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
    check('the check reads 1.9.2 and replaces only what changed', rc == 0 and out['installed'] == '1.9.2' == v0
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
    check('the 1.9.2 release is in the git history', False, 'no v1.9.2 tag and no commit 735a2bd')

bad = [r for r in res if not r[1]]
for n, ok, info in res:
    print((' - ' if ok else ' X ') + n + ('' if ok else ' => ' + info))
print(f'bad {len(bad)} of {len(res)}')
sys.exit(1 if bad else 0)
