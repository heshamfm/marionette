"""Tests for what Marionette 1.8.2 changed, and for the upgrade of a 1.8.1 installation.

Run from the repository root:
    python3 tests/test_release_1_8_2.py
Prints one line per check and ends with "bad N of M". The upgrade checks build a real 1.8.1 installation from the
repository history (git), so they are skipped, and said so, when the history is not there.
"""
import json
import os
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
    res.append((name, bool(cond), str(info)[:400]))


def run(args, cwd=None, env=None):
    p = subprocess.run([sys.executable] + args, capture_output=True, text=True, cwd=cwd, env=env)
    try:
        out = json.loads(p.stdout)
    except ValueError:
        out = p.stdout
    return p.returncode, out, p.stderr


F = tempfile.mkdtemp(prefix='m182_')
os.makedirs(os.path.join(F, 'db'))
DB = os.path.join(F, 'db', 'marionette.db')
door, ME, MAR = mdb.init(DB, 'Dana Owner', 'dana@example.com', timezone='UTC')
ENV = dict(os.environ, MARIONETTE_DB=DB)
MR = os.path.join(DB_T, 'mrun.py')
open(os.path.join(F, 'channels.md'), 'w').write('# channels\n')
open(os.path.join(F, 'decisions.md'), 'w').write('')


def mr(*a):
    if a[0] == 'run-end' and '--failed' not in a:   # 1.9.2: a scheduled run runs its check before it ends
        run([MR, 'gate', '--run', a[a.index('--run') + 1], '--channels-file', os.devnull], env=ENV)
    return run([MR] + list(a), env=ENV)


def con():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


def gate(r):
    p = subprocess.run([sys.executable, MR, 'gate', '--run', r, '--channels-file', os.path.join(F, 'channels.md')],
                       capture_output=True, text=True, env=ENV)
    return p.stdout


check('the programs are release 1.8.2 or later', tuple(int(x) for x in mdb.VERSION.split('.')) >= (1, 8, 2), mdb.VERSION)

# ---- an earlier run makes the items, a question and a draft
rc, out, _ = mr('run-start', '--kind', 'session')
R0 = str(out['run'])
rc, out, _ = mr('record', '--run', R0, '--channel', 'Claude sessions', '--type', 'session', '--external-id', 's1.md',
                '--title', 'session', '--read', 'full')
S = str(out['id'])


def item(title, typ='commitment'):
    a = ['new-item', '--run', R0, '--type', typ, '--title', title, '--holder', 'me', '--source', S, '--quote',
         'quote for ' + title, '--details', json.dumps({'text': 'x'}), '--next-check', '2099-01-01']
    if typ == 'commitment':
        a += ['--promised-by', 'me']
    return str(mr(*a)[1]['id'])


I_DONE, I_PLAIN, I_DELEG, I_DRAFT = item('Four commitments of the partners meeting'), item('Renew the key'), \
    item('Review the agreement'), item('Ask the team for the contracts')
OPTS = ['Publish the release and upgrade', 'Put the old programs back', 'Leave it as it is']
rc, out, _ = mr('ask', '--run', R0, '--question', 'The programs were changed locally.\nIt needs you because an '
                'upgrade needs your approval.', '--source', S, '--quote', 'q', '--options', json.dumps(OPTS),
                '--recommend', OPTS[0])
check('a question with full options and a recommendation among them is asked', rc == 0, out)
Q_LETTER = str(out['id'])
rc, out, _ = mr('ask', '--run', R0, '--question', 'Where is the verdict of the committee?', '--source', S,
                '--quote', 'q2')
Q_WORDS = str(out['id'])
d2 = mdb.Door(DB)
d2.ctx = {'actor': 'program', 'action': 'create', 'run': None, 'evidence_id': None, 'held': None}
d2.conn.execute('BEGIN IMMEDIATE')
gch = d2.new_thing('channel', 'gmail')
d2.conn.execute("INSERT INTO channel(thing_id,connection) VALUES(?,?)", (gch, 'connector'))
d2.conn.execute('COMMIT')
d2.conn.close()
rc, o1, _ = mr('ask', '--run', R0, '--question', 'Which one?', '--source', S, '--quote', 'q', '--options', '["a", "b", "c"]')
rc2, o2, _ = mr('ask', '--run', R0, '--question', 'x ' * 250, '--source', S, '--quote', 'q')
rc3, o3, _ = mr('ask', '--run', R0, '--question', 'Which one?', '--source', S, '--quote', 'q', '--options',
                json.dumps(OPTS), '--recommend', 'a')
check('ask refuses options that are bare letters', rc == 2 and 'bare letter' in str(o1), o1)
check('ask refuses a question written as one long paragraph', rc2 == 2 and 'short' in str(o2), o2)
check('ask refuses a recommendation that is not one of the options', rc3 == 2, o3)
tf = os.path.join(F, 'draft.txt')
open(tf, 'w').write('Dear team, please send the contracts.')
rc, out, _ = mr('draft', '--run', R0, '--item', I_DRAFT, '--channel', 'gmail', '--kind', 'new', '--recipients',
                '["team@example.com"]', '--subject', 'Contracts', '--text-file', tf, '--mail-draft-id', 'r-1',
                '--link', 'https://mail.example.com/#drafts/r-1')
check('draft takes the link the mail tool returned', rc == 0, out)
DR = str(out.get('id'))
rc, bad_link, _ = mr('draft', '--run', R0, '--item', I_PLAIN, '--channel', 'gmail', '--kind', 'new', '--recipients',
                     '["x@example.com"]', '--text-file', tf, '--link', 'javascript:alert(1)')
check('a link that is not https is refused', rc == 2, bad_link)
mr('verdict', '--run', R0, '--source', S, '--verdict', 'linked')
rc, out, _ = mr('run-end', '--run', R0)
check('the first run ends', rc == 0, out)

# ---- a scheduled run applies what the owner sent from the panel
rc, out, _ = mr('run-start', '--kind', 'schedule')
R = str(out['run'])
batch = {'batches': [{'id': 'b20260101T0900aaaa', 'submitted_at': '2026-01-01 09:00', 'lines': [
    {'item': int(I_DONE), 'action': 'done', 'reason': 'It is all done except the sales agent.'},
    {'item': int(I_PLAIN), 'action': 'done', 'reason': ''},
    {'item': int(I_DELEG), 'action': 'custom', 'reason': 'Review it and advise me whether to sign.'},
    {'item': int(Q_LETTER), 'action': 'answer', 'answer': OPTS[0], 'reason': ''},
    {'item': int(Q_WORDS), 'action': 'answer', 'answer': 'Give me the link to that session.', 'other': True,
     'reason': ''},
]}]}
bf = os.path.join(F, 'batch.json')
json.dump(batch, open(bf, 'w'))
rc, out, _ = mr('apply-panel', '--run', R, '--file', bf, '--out', os.path.join(F, 'r1.json'))
L = json.load(open(os.path.join(F, 'r1.json')))['b20260101T0900aaaa']['lines']
check('every line is applied', [x['ok'] for x in L] == [True] * 5, L)
check('words typed beside "done" open an item for Marionette', L[0].get('follow_up'), L[0])
check('a button with no words opens nothing', 'follow_up' not in L[1], L[1])
check('instructions hand the item itself to Marionette and open no second item', 'follow_up' not in L[2], L[2])
check('an answer by option opens an item for Marionette', L[3].get('follow_up'), L[3])
check('an answer in words opens an item for Marionette', L[4].get('follow_up'), L[4])
c = con()
fu = c.execute('SELECT t.title, f.holder_id, f.status, f.next_check, f.details FROM followup f JOIN thing t ON '
               't.id=f.thing_id WHERE t.id=?', (L[0]['follow_up'],)).fetchone()
d = json.loads(fu['details'])
check('the remark item is held by Marionette, open, due today, and carries the owner\'s words',
      fu['holder_id'] == MAR and fu['status'] == 'open' and fu['next_check'] and fu['title'].startswith('[your remark] ')
      and 'except the sales agent' in d['text'] and d['follows'] == int(I_DONE), dict(fu))
quote = c.execute('SELECT quote FROM evidence WHERE thing_id=? ORDER BY id', (L[0]['follow_up'],)).fetchone()[0]
check('its story quotes the owner word for word', quote == 'It is all done except the sales agent.', quote)
d3 = json.loads(c.execute('SELECT details FROM followup WHERE thing_id=?', (L[3]['follow_up'],)).fetchone()[0])
check('the answer item carries the question, the options offered and the option chosen in full',
      'changed locally' in d3.get('about_question', '') and d3.get('options_offered') == OPTS
      and 'Answer: Publish the release and upgrade' in d3['text'], d3)
d4 = json.loads(c.execute('SELECT details FROM followup WHERE thing_id=?', (L[4]['follow_up'],)).fetchone()[0])
check('an answer that is none of the options says so', d4.get('none_of_the_options') and 'none of the options' in d4['text'], d4)
check('the answered question itself is closed as before', c.execute(
    'SELECT status FROM followup WHERE thing_id=?', (int(Q_LETTER),)).fetchone()[0] == 'done')
rc, brief, _ = run([MR, 'brief'], env=ENV)
sec = brief.split('## DELEGATED TO MARIONETTE')[1].split('##')[0]
check('the brief lists the three new items and the delegated one', sec.startswith(' (4)'), sec[:200])

rc, out, _ = mr('apply-panel', '--run', R, '--file', bf, '--out', os.path.join(F, 'r2.json'))
L2 = json.load(open(os.path.join(F, 'r2.json')))['b20260101T0900aaaa']['lines']
n = con().execute("SELECT count(*) FROM followup WHERE json_extract(details,'$.follows') IS NOT NULL").fetchone()[0]
check('applying the batch again opens no second item and names the first',
      n == 3 and L2[0].get('follow_up') == L[0]['follow_up'] and all(x.get('already') for x in L2), (n, L2))

# ---- the run cannot end, and the check names them, until each is handled
g = gate(R)
check('the end-of-run check names every panel item left untouched',
      g.count('came from the panel in this run') == 4, g)
rc, out, _ = mr('run-end', '--run', R)
check('a scheduled run cannot end while a panel item is untouched', rc == 2 and 'from the panel' in str(out), out)
FU = [str(L[i]['follow_up']) for i in (0, 3, 4)]
rc, out, _ = mr('story', '--run', R, '--item', FU[0], '--source', S, '--quote',
                'opened an item for the sales agent, the part not done')
rc, out, _ = mr('act', '--run', R, '--item', FU[0], '--action', 'complete', '--params', '{"close_reason": "done"}',
                '--source', S, '--quote', 'opened an item for the sales agent, the part not done')
check('Marionette completes a panel item after acting on it', rc == 0, out)
mr('story', '--run', R, '--item', FU[1], '--source', S, '--quote', 'release prepared; the upgrade waits for approval')
mr('story', '--run', R, '--item', FU[2], '--source', S, '--quote', 'the session file is sessions/x.md; told in the message')
rc, out, _ = mr('run-end', '--run', R)
check('one item still untouched (the delegated one) still holds the run', rc == 2 and I_DELEG in str(out), out)
mr('story', '--run', R, '--item', I_DELEG, '--source', S, '--quote', 'agreement read in full; briefing written')
check('the check no longer names items the run recorded on', 'came from the panel in this run' not in gate(R), gate(R))

# ---- drafts: looked up, never asked
g = gate(R)
check('the end-of-run check names a waiting draft the run did not look up',
      f'Draft {DR} waits for the owner and this run did not look it up' in g, g)
rc, out, _ = mr('draft-check', '--run', R, '--item', DR)
check('draft-check records that the draft is still there', rc == 0, out)
check('after the check the draft is no longer named', 'did not look it up' not in gate(R))
pd = os.path.join(F, 'panel.json')
mr('panel-data', '--out', pd)
_dl = [x for x in json.load(open(pd, encoding='utf-8'))['drafts'] if str(x['id']) == DR]
dd = _dl[0] if _dl else {}
check('the panel shows the draft with its link and the time and result of the check',
      dd.get('link') == 'https://mail.example.com/#drafts/r-1' and dd.get('checked_state') == 'waiting'
      and dd.get('checked_at'), dd)
rc, out, _ = mr('act', '--run', R, '--item', DR, '--action', 'check', '--actor', 'user', '--source', S, '--quote', 'x')
check('only a run checks a draft, never the owner\'s name', rc == 2, out)
rc, out, _ = mr('run-end', '--run', R)
check('the run ends once everything from the panel is handled', rc == 0, out)

# ---- a session is not held (the owner is there), a failed run can always end
rc, out, _ = mr('run-start', '--kind', 'session')
R2 = str(out['run'])
I5 = None
rc, out, _ = mr('record', '--run', R2, '--channel', 'Claude sessions', '--type', 'session', '--external-id', 's2.md',
                '--title', 'session 2', '--read', 'full')
S2 = str(out['id'])
rc, out, _ = mr('new-item', '--run', R2, '--type', 'commitment', '--title', 'Call the bank', '--holder', 'me',
                '--promised-by', 'me', '--source', S2, '--quote', 'q', '--details', '{"text": "x"}', '--next-check',
                '2099-01-01')
I5 = int(out['id'])
json.dump({'batches': [{'id': 'b20260102T0900bbbb', 'submitted_at': '2026-01-02 09:00', 'lines': [
    {'item': I5, 'action': 'note', 'reason': 'Check whether the transfer arrived.'}]}]}, open(bf, 'w'))
mr('apply-panel', '--run', R2, '--file', bf, '--out', os.path.join(F, 'r3.json'))
check('a note with words opens an item too', json.load(open(os.path.join(F, 'r3.json')))['b20260102T0900bbbb'][
    'lines'][0].get('follow_up'))
mr('verdict', '--run', R2, '--source', S2, '--verdict', 'linked')
rc, out, _ = mr('run-end', '--run', R2)
check('a session may end with a panel item open (it stays in the brief)', rc == 0, out)

# ---- 1.8.3: a ready phrase opens nothing, and closing what is already closed is not a refusal
rc, out, _ = mr('run-start', '--kind', 'session')
R3 = str(out['run'])
json.dump({'batches': [{'id': 'b20260103T0900cccc', 'submitted_at': '2026-01-03 09:00', 'lines': [
    {'item': int(I_PLAIN), 'action': 'done', 'reason': 'I did it myself', 'canned': True},
    {'item': int(I_DONE), 'action': 'done', 'reason': 'Also tell the partners it is done.'},
    {'item': I5, 'action': 'done', 'reason': 'I did it myself', 'canned': True}]}]}, open(bf, 'w'))
mr('apply-panel', '--run', R3, '--file', bf, '--out', os.path.join(F, 'r4.json'))
L4 = json.load(open(os.path.join(F, 'r4.json')))['b20260103T0900cccc']['lines']
check('done on an item already done is answered "already", never refused',
      L4[0]['ok'] and L4[0].get('already') and 'follow_up' not in L4[0], L4[0])
check('words typed with it are still read', L4[1]['ok'] and L4[1].get('already') and L4[1].get('follow_up'), L4[1])
check('a ready phrase closes the item and opens nothing', L4[2]['ok'] and 'follow_up' not in L4[2] and
      con().execute('SELECT status FROM followup WHERE thing_id=?', (I5,)).fetchone()[0] == 'done', L4[2])
mr('run-end', '--run', R3)

# ---- the page and the programs carry nothing of one owner
page = open(os.path.join(ROOT, 'marionette', 'templates', 'panel', 'panel.html'), encoding='utf-8').read()
check('the page shows the draft link, the check and the files', 'openDraft' in page and 'checked_at' in page
      and 'it.files' in page)
check('the page marks a ready phrase', 'ln.canned = true' in page)
check('the page lists the options one per line and always offers "none of these"', 'L.other' in page and
      'ln.other = true' in page and '<select' not in page.split('qopts')[1])
code = ''.join(open(os.path.join(DB_T, f), encoding='utf-8').read() for f in
               ('mdb.py', 'mrun.py', 'upgrade.py', 'drive_files.py', 'db_usage.md')) + page
code = code.replace('Marionette by Hesham Elmahdy (github.com/heshamfm)', '')
check('no name, company or place of one owner in the programs, the guide or the page',
      not [w for w in ('hesham', 'odootec', 'cairo', 'هشام') if w in code.lower()])

# ---- files named in items, and the register of Drive copies
W = tempfile.mkdtemp(prefix='m182w_')
FF = os.path.join(W, 'Marionette', 'followup')
os.makedirs(os.path.join(FF, 'outputs'))
os.makedirs(os.path.join(FF, 'data'))
os.makedirs(os.path.join(FF, 'view'))
os.makedirs(os.path.join(FF, 'db'))
DB2 = os.path.join(FF, 'db', 'marionette.db')
mdb.init(DB2, 'Dana Owner', 'dana@example.com', timezone='UTC')
ENV2 = dict(os.environ, MARIONETTE_DB=DB2)
open(os.path.join(FF, 'outputs', 'Passport_Plan.md'), 'w').write('plan')
json.dump({'computer_root': '/Users/dana/Work'}, open(os.path.join(FF, 'state.json'), 'w'))
rc, out, _ = run([MR, 'run-start', '--kind', 'session'], env=ENV2, cwd=FF)
RW = str(out['run'])
rc, out, _ = run([MR, 'record', '--run', RW, '--channel', 'Claude sessions', '--type', 'session', '--external-id',
                  's.md', '--title', 's', '--read', 'full'], env=ENV2, cwd=FF)
rc, out, _ = run([MR, 'new-item', '--run', RW, '--type', 'commitment', '--title', 'Renew the passport: see Passport_Plan.md',
                  '--holder', 'me', '--promised-by', 'me', '--source', str(out['id']), '--quote', 'q', '--details',
                  '{"text": "x"}', '--next-check', '2099-01-01'], env=ENV2, cwd=FF)
run([MR, 'panel-data', '--out', 'view/panel_data.json'], env=ENV2, cwd=FF)
pdw = json.load(open(os.path.join(FF, 'view', 'panel_data.json'), encoding='utf-8'))
fl = (pdw['on_you'] + pdw['late'])[0]['files']
check('an item names where its file is on the computer',
      fl and fl[0]['path'] == '/Users/dana/Work/Marionette/followup/outputs/Passport_Plan.md', fl)
DF = os.path.join(DB_T, 'drive_files.py')
rc, pend, _ = run([DF, 'pending'], cwd=FF)
check('drive_files lists the file that has no Drive copy', rc == 0 and len(pend) == 1 and len(pend[0]['sha256']) == 64, pend)
rc, out, _ = run([DF, 'add', '--rel', pend[0]['rel'], '--sha256', pend[0]['sha256'], '--id', 'X1', '--url',
                  'https://drive.example.com/X1'], cwd=FF)
rc, pend2, _ = run([DF, 'pending'], cwd=FF)
run([MR, 'panel-data', '--out', 'view/panel_data.json'], env=ENV2, cwd=FF)
pdw = json.load(open(os.path.join(FF, 'view', 'panel_data.json'), encoding='utf-8'))
check('once copied it is no longer pending, and the item carries the Drive link',
      pend2 == [] and (pdw['on_you'] + pdw['late'])[0]['files'][0]['url'] == 'https://drive.example.com/X1', pend2)
rc, out, _ = run([DF, 'add', '--rel', 'x', '--sha256', 'short', '--id', 'X', '--url', 'http://x'], cwd=FF)
check('a copy with a bad link or hash is refused', rc == 2, out)

# ============================================================== the upgrade from 1.8.1
HAVE = subprocess.run(['git', '-C', ROOT, 'cat-file', '-e', 'v1.8.1^{commit}'], capture_output=True).returncode == 0
if not HAVE:
    print(' ~ upgrade checks skipped: the tag v1.8.1 is not in this copy of the repository')
else:
    G = tempfile.mkdtemp(prefix='m181_')
    os.makedirs(os.path.join(G, 'tools'))
    os.makedirs(os.path.join(G, 'db'))
    for n in ('mdb.py', 'mrun.py', 'schema_v0.1.sql', 'seed_v0.1.py', 'migrate.py', 'upgrade.py', 'db_usage.md',
              'doors/brief.py', 'doors/run_gate.py', 'doors/build_status.py'):
        blob = subprocess.run(['git', '-C', ROOT, 'show', f'v1.8.1:marionette/templates/db/{n}'],
                              capture_output=True).stdout
        open(os.path.join(G, 'tools', os.path.basename(n)), 'wb').write(blob)
    code = ("import sys, json\nsys.path.insert(0, sys.argv[1])\nimport mdb\n"
            "d, me, mar = mdb.init(sys.argv[2], 'Old Owner', 'old@example.com', timezone='UTC')\nprint(mdb.VERSION)\n")
    p = subprocess.run([sys.executable, '-c', code, os.path.join(G, 'tools'), os.path.join(G, 'db', 'marionette.db')],
                       capture_output=True, text=True)
    check('a 1.8.1 installation is built', p.returncode == 0 and p.stdout.strip() == '1.8.1', p.stderr or p.stdout)
    json.dump({'mode': 'live'}, open(os.path.join(G, 'state.json'), 'w'))
    open(os.path.join(G, 'runs.log'), 'w').write('')
    UP = os.path.join(DB_T, 'upgrade.py')
    rc, out, _ = run([UP, '--followup', G, '--check'])
    acts = {f['file']: f['action'] for f in out.get('files', [])} if isinstance(out, dict) else {}
    check('check: reads it as 1.8.1, replaces the published copies and installs the new program',
          rc == 0 and out['installed'] == '1.8.1' and acts.get('mrun.py') == 'replace' and
          acts.get('drive_files.py') == 'install' and 'keep_changed' not in acts.values(), out)
    check('check: proposes the rules of 1.8.2 for the owner\'s manual',
          any(x.endswith('1.8.2.md') for x in out.get('rules_to_propose', [])), out.get('rules_to_propose'))
    # the trial that ran in one installation before publication is known, a file changed by hand is not
    shutil.copyfile(os.path.join(G, 'tools', 'mrun.py'), os.path.join(G, 'mrun.keep'))
    open(os.path.join(G, 'tools', 'db_usage.md'), 'a').write('\nmy own note\n')
    rc, out, _ = run([UP, '--followup', G, '--check'])
    acts = {f['file']: f['action'] for f in out['files']}
    check('check: a guide changed by hand is kept, never overwritten', acts.get('db_usage.md') == 'keep_changed', acts)
    rc, out, err = run([UP, '--followup', G, '--apply', '--approval', 'yes, upgrade'])
    check('apply succeeds', rc == 0 and out.get('applied'), (out, err))
    g = sqlite3.connect(os.path.join(G, 'db', 'marionette.db'))
    check('apply: the release is recorded and the permission to check a draft exists',
          g.execute("SELECT value FROM meta WHERE key='marionette_version'").fetchone()[0] == mdb.VERSION and
          g.execute("SELECT count(*) FROM action_rule WHERE scope='draft' AND action='check'").fetchone()[0] == 2)
    check('apply: the new guide sits beside the changed one, and the new program is installed',
          os.path.exists(os.path.join(G, 'tools', 'db_usage.md.new-' + mdb.VERSION)) and
          os.path.exists(os.path.join(G, 'tools', 'drive_files.py')))
    rc, v, _ = run([os.path.join(G, 'tools', 'mrun.py'), 'version'], env=dict(os.environ, MARIONETTE_DB=os.path.join(G, 'db', 'marionette.db')))
    check('the installed programs answer as this release', v == {'installed': mdb.VERSION, 'programs': mdb.VERSION}, v)
    rc, out, _ = run([UP, '--followup', G, '--undo'])
    check('undo puts the 1.8.1 programs back', rc == 0 and open(os.path.join(G, 'tools', 'mrun.py'), 'rb').read() ==
          open(os.path.join(G, 'mrun.keep'), 'rb').read(), out)

bad = [r for r in res if not r[1]]
for name, good, info in res:
    print((' - ' if good else ' X ') + name + ('' if good else ' => ' + info))
print(f'bad {len(bad)} of {len(res)}')
sys.exit(1 if bad else 0)
