"""Tests for what Marionette 1.9.2 changed.

Run from the repository root:
    python3 tests/test_release_1_9_2.py
The upgrade part rebuilds a real 1.9.1 installation from the tag v1.9.1, so it needs the git history.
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


F = tempfile.mkdtemp(prefix='m192_')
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


# ---- the same item is never opened twice; a duplicate for-information item can be merged
rc, out, _ = item('The office moves in March')
A = out['id']
rc, out, _ = item('The office moves in March!')
check('the same title, holder and source is refused', rc == 2 and str(A) in str(out), out)
rc, out, _ = item('The office moves in March', src=G2)
B = out.get('id')
check('the same title from another source is accepted', rc == 0, out)
rc, out, _ = item('The office is moving, says Ali')
C = out.get('id')
check('another title from the same source is accepted', rc == 0, out)
rc, out, _ = mr('act', '--run', RS, '--item', B, '--action', 'merge', '--params', json.dumps({'into': A}),
                '--source', G2, '--quote', 'the news')
check('Claude does not merge two items that rest on different sources', rc == 2 and 'same source' in str(out), out)
rc, out, _ = mr('act', '--run', RS, '--item', C, '--action', 'merge', '--params', json.dumps({'into': A}),
                '--source', G, '--quote', 'the news')
check('a new for-information duplicate is merged into the one kept', rc == 0 and out['status'] == 'seen', out)
c = sqlite3.connect(DB)
check('it is closed as merged, and linked to the one kept',
      c.execute('SELECT close_reason FROM followup WHERE thing_id=?', (C,)).fetchone()[0] == 'merged'
      and c.execute("SELECT 1 FROM link WHERE from_id=? AND to_id=? AND role='merged_into'", (C, A)).fetchone())
c.close()

# ---- jobs: due, skipped, paused, resumed
d = mdb.Door(DB)
J = d.do('create', 'user', type='job', params={'title': 'daily_note', 'instructions': 'write the note',
         'schedule': {'every': 'day', 'at': '00:00'}}, evidence={'source': S, 'quote': 'write me a daily note'})['id']
d.conn.execute('UPDATE thing SET created_at=? WHERE id=?', (day(-9) + ' 08:00:00', J))
d.conn.execute('UPDATE job SET last_period=? WHERE thing_id=?', (day(-2), J))
check('two periods are due', [x['period'] for x in d.due_jobs()] == [day(-1), day(0)], d.due_jobs())
d.conn.close()
mr('verdict', '--run', RS, '--source', S, '--verdict', 'linked')
rc, out, _ = mr('run-end', '--run', RS)
check('a session ends without the end-of-run check', rc == 0, out)

rc, out, _ = mr('run-start', '--kind', 'schedule')
R = out['run']
rc, out, _ = mr('run-end', '--run', R)
check('a scheduled run does not end without the end-of-run check', rc == 2 and 'gate --run' in str(out), out)
rc, txt = gate(R)
check('the check names each due job that was not run', rc == 1 and txt.count('daily_note') == 2 and 'VIOLATION' in txt, txt)
rc, out, _ = mr('job-skip', '--run', R, '--job', 'daily_note', '--period', day(-1), '--code', 'tool_absent',
                '--text', 'left for the capacity of this run')
check('capacity is not a reason to leave a job', rc == 2, out)
rc, out, _ = mr('job-skip', '--run', R, '--job', 'daily_note', '--period', day(-1), '--code', 'not_due',
                '--text', 'it can be done by the next one')
check('only a failed tool, page or permission is', rc == 2, out)
rc, out, _ = mr('job-skip', '--run', R, '--job', 'daily_note', '--period', '2001-01-01', '--code', 'tool_absent',
                '--text', 'the calendar connector is missing')
check('a period that is not due is refused', rc == 2, out)
rc, out, _ = mr('job-skip', '--run', R, '--job', 'daily_note', '--period', day(-1), '--code', 'tool_absent',
                '--text', 'the calendar connector is missing')
rc2, txt = gate(R)
check('a job left for a missing tool is a note, the other still a violation',
      rc == 0 and len(re.findall(r'VIOLATION: Job daily_note', txt)) == 1 and 'calendar connector' in txt, txt)
rc, out, _ = mr('skip', '--run', R, '--channel', 'gmail', '--code', 'tool_absent', '--text', 'no capacity left in this run')
check('capacity is not a reason to leave a channel either', rc == 2, out)
rc, out, _ = mr('run-end', '--run', R)
check('after the check the run ends, and run-end says what it found',
      rc == 0 and out['end_of_run_check']['violations'] >= 1 and out['end_of_run_check']['at'], out)
rc, out, _ = mr('run-start', '--kind', 'schedule')
R2 = out['run']
rc, out, _ = mr('run-end', '--run', R2, '--failed')
check('a failed run still ends without the check', rc == 0 and out['status'] == 'failed', out)

rc, out, _ = mr('run-start', '--kind', 'session')
RS = out['run']
rc, out, _ = mr('job-pause', '--run', RS, '--job', 'daily_note', '--source', G, '--quote', 'stop it')
check("a pause rests on the owner's words in a session", rc == 2, out)
rc, out, _ = mr('job-pause', '--run', RS, '--job', 'daily_note', '--source', S, '--quote', 'stop the daily note')
check('the owner pauses a job', rc == 0 and out['status'] == 'paused', out)
# as if it had been paused five days ago, with one period before the pause never done
d = mdb.Door(DB)
d.do('resume', 'user', J, evidence={'source': S, 'quote': 'start it again'})
d.conn.execute('UPDATE job SET last_period=? WHERE thing_id=?', (day(-6), J))
d.conn.close()
d = mdb.Door(DB, now=lambda: day(-5) + ' 12:00:00')
d.do('pause', 'user', J, evidence={'source': S, 'quote': 'stop the daily note'})
d.conn.close()
rc, out, _ = mr('job-resume', '--run', RS, '--job', J, '--source', S, '--quote', 'start it again')
check('a resumed job owes nothing for the pause, and names what was due before it',
      rc == 0 and out['periods_not_owed'] == [day(n) for n in (-4, -3, -2, -1, 0)]
      and out['not_done_before_the_pause'] == [day(-5)], out)
d = mdb.Door(DB)
check('nothing is due after the resume', d.due_jobs() == [], d.due_jobs())
d.conn.close()

# ---- the panel's data always fits
rc, out, _ = mr('panel-data', '--out', PANEL)
check('a small panel is not shortened', rc == 0 and 'shortened' not in out and 'omitted' not in out, out)
rc, out, _ = item('Answer Ali about the offer', type='reply_needed', details={'request': 'ش' * 390},
                  more=('--requested-by', ALI))
MINE = out.get('id')
check('an item of the owner is open', rc == 0, out)
d = mdb.Door(DB)
for i in range(260):
    d.do('create', 'claude', type='commitment', evidence={'source': G, 'quote': 'ننتظر الرد ' * 12}, params={
        'title': f'بند رقم {i} ينتظر ردًا من علي بخصوص العرض ' + 'نص ' * 30, 'holder': ALI, 'promised_by': ALI,
        'next_check': day(1 + i % 20), 'details': {'text': '\n'.join(['وصف طويل لما حدث في هذا البند ' * 10] * 5)}})
d.conn.close()
rc, out, _ = mr('panel-data', '--out', PANEL)
size = os.path.getsize(PANEL)
pd = json.load(open(PANEL, encoding='utf-8'))
check('260 long items waiting on others fit the limit', rc == 0 and size <= 240 * 1024, (size, out))
check('what was shortened is said in the output and in the data',
      'waiting' in out.get('shortened', []) and 'waiting' in pd['shortened'], out)
check('shown and left out add up to all of them', len(pd['waiting']) + pd.get('omitted', {}).get('waiting', 0) == 260,
      (len(pd['waiting']), pd.get('omitted')))
check("the owner's own item keeps its text", any(x['id'] == MINE and x['summary'] == 'ش' * 390
                                               for x in pd['on_you'] + pd['late']))
d = mdb.Door(DB)
for i in range(700):
    d.do('create', 'claude', type='commitment', evidence={'source': G, 'quote': 'ننتظر'}, params={
        'title': f'بند إضافي {i} ' + 'نص ' * 60, 'holder': ALI, 'promised_by': ALI, 'next_check': day(40),
        'details': {'text': 'وصف'}})
d.conn.close()
rc, out, _ = mr('panel-data', '--out', PANEL)
pd = json.load(open(PANEL, encoding='utf-8'))
check('960 items still fit: the farthest dates are left out and counted',
      rc == 0 and os.path.getsize(PANEL) <= 240 * 1024 and pd['omitted']['waiting'] > 0
      and len(pd['waiting']) + pd['omitted']['waiting'] == 960, out)
check('the nearest dates are the ones kept', max(x['next_check'] for x in pd['waiting'])[:10] <= day(42)
      and sum(x['title'].startswith('بند رقم') for x in pd['waiting']) == min(260, len(pd['waiting'])))
check("and the owner's own item is there", any(x['id'] == MINE for x in pd['on_you'] + pd['late']))
page = read('marionette', 'templates', 'panel', 'panel.html')
check('the page says in both languages what was shortened and left out',
      page.count(' shortened: "') == 2 and page.count(' omitted: (n)') == 2 and 'report.omitted' in page)

# ---- days in words
node = shutil.which('node')
if node:
    js = '\n'.join('f.push(' + m + ');' for m in re.findall(r'ago: (\(n\) => .*?), at: ', page))
    out = subprocess.run([node, '-e', 'const f=[];' + js + 'console.log(JSON.stringify(f.map(g=>[1,2,3,6,10,11,99,100,103].map(g))))'],
                         capture_output=True, text=True)
    en, ar = json.loads(out.stdout)
    check('days in English', en[:2] == ['1 day ago', '2 days ago'], en)
    check('days in Arabic', ar == ['منذ يوم', 'منذ يومين', 'منذ 3 أيام', 'منذ 6 أيام', 'منذ 10 أيام', 'منذ 11 يومًا',
                                   'منذ 99 يومًا', 'منذ 100 يوم', 'منذ 103 أيام'], ar)

# ---- the upgrade of a real 1.9.1 installation, and its undo
have = subprocess.run(['git', '-C', ROOT, 'rev-parse', '-q', '--verify', 'v1.9.1^{commit}'], capture_output=True).returncode == 0
if have:
    old = tempfile.mkdtemp(prefix='m191src_')
    tar = subprocess.run(['git', '-C', ROOT, 'archive', 'v1.9.1', 'marionette/templates/db'], capture_output=True).stdout
    subprocess.run(['tar', 'x', '-C', old], input=tar)
    src = os.path.join(old, 'marionette', 'templates', 'db')
    I = tempfile.mkdtemp(prefix='m191inst_')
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
    c.execute("INSERT OR REPLACE INTO meta(key,value) VALUES('marionette_version','1.9.1')")
    c.commit()
    n0 = c.execute('SELECT count(*) FROM action_rule').fetchone()[0]
    c.close()
    UP = os.path.join(DB_T, 'upgrade.py')
    rc, out, err = run([UP, '--followup', I, '--check'])
    acts = {f['file']: f['action'] for f in out['files']}
    check('the check reads 1.9.1 and replaces only what changed', rc == 0 and out['installed'] == '1.9.1'
          and 'keep_changed' not in acts.values() and acts['mrun.py'] == 'replace' and acts['mdb.py'] == 'replace', (out, err))
    rc, out, err = run([UP, '--followup', I, '--apply'])
    c = sqlite3.connect(IDB)
    n1 = c.execute('SELECT count(*) FROM action_rule').fetchone()[0]
    v1 = c.execute("SELECT value FROM meta WHERE key='marionette_version'").fetchone()[0]
    c.close()
    check('the upgrade applies and adds three permission lines', rc == 0 and out.get('applied') and v1 == V
          and n1 - n0 == 3 == out['permission_lines_added'], (n0, n1, out, err))
    e2 = dict(os.environ, MARIONETTE_DB=IDB)
    M2 = os.path.join(I, 'tools', 'mrun.py')
    open(os.path.join(I, 'channels.md'), 'w').write('# channels\n')
    r = run([M2, 'run-start', '--kind', 'schedule'], env=e2)[1]['run']
    a = run([M2, 'run-end', '--run', str(r)], env=e2)
    run([M2, 'gate', '--run', str(r)], env=e2)
    b = run([M2, 'run-end', '--run', str(r)], env=e2)
    check('the upgraded installation asks for the check, then ends the run', a[0] == 2 and b[0] == 0, (a, b))
    rc, out, err = run([UP, '--followup', I, '--undo'])
    c = sqlite3.connect(IDB)
    check('undo puts the database and the programs back', rc == 0
          and c.execute('SELECT count(*) FROM action_rule').fetchone()[0] == n0
          and open(M2, 'rb').read() == open(os.path.join(src, 'mrun.py'), 'rb').read(), (out, err))
    c.close()

bad = [r for r in res if not r[1]]
for n, ok, info in res:
    print((' - ' if ok else ' X ') + n + ('' if ok else ' => ' + info))
print(f'bad {len(bad)} of {len(res)}')
sys.exit(1 if bad else 0)
