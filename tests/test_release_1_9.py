"""Tests for what Marionette 1.9 changed, and for the upgrade of a 1.8.3 installation.

Run from the repository root:
    python3 tests/test_release_1_9.py
Prints one line per check and ends with "bad N of M". The upgrade checks build a real 1.8.3 installation from the
repository history (git), so they are skipped, and said so, when the history is not there.
"""
import datetime
import json
import os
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


F = tempfile.mkdtemp(prefix='m19_')
for d in ('db', 'outputs', 'view'):
    os.makedirs(os.path.join(F, d))
DB = os.path.join(F, 'db', 'marionette.db')
door, ME, MAR = mdb.init(DB, 'Dana Owner', 'dana@example.com', timezone='UTC')
door.conn.close()
ENV = dict(os.environ, MARIONETTE_DB=DB)
MR = os.path.join(DB_T, 'mrun.py')
open(os.path.join(F, 'channels.md'), 'w').write('# channels\n')
open(os.path.join(F, 'decisions.md'), 'w').write('')


def mr(*a):
    if a[0] == 'run-end' and '--failed' not in a:   # 1.9.2: a scheduled run runs its check before it ends
        run([MR, 'gate', '--run', a[a.index('--run') + 1], '--channels-file', os.devnull], env=ENV)
    return run([MR] + list(a), env=ENV, cwd=F)


def con():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


def gate(r):
    p = subprocess.run([sys.executable, MR, 'gate', '--run', r, '--channels-file', os.path.join(F, 'channels.md')],
                       capture_output=True, text=True, env=ENV)
    return p.stdout


check('the programs are release 1.9 or a later 1.9.x', mdb.VERSION.startswith('1.9'), mdb.VERSION)

d2 = mdb.Door(DB)
d2.ctx = {'actor': 'program', 'action': 'create', 'run': None, 'evidence_id': None, 'held': None}
d2.conn.execute('BEGIN IMMEDIATE')
gch = d2.new_thing('channel', 'gmail')
d2.conn.execute("INSERT INTO channel(thing_id,connection) VALUES(?,?)", (gch, 'connector'))
d2.conn.execute('COMMIT')
d2.conn.close()

rc, out, _ = mr('run-start', '--kind', 'session')
R0 = str(out['run'])
rc, out, _ = mr('record', '--run', R0, '--channel', 'Claude sessions', '--type', 'session', '--external-id', 's1.md',
                '--title', 'session', '--read', 'full')
S = str(out['id'])
rc, out, _ = mr('record', '--run', R0, '--channel', 'gmail', '--type', 'message', '--external-id', 'm-own',
                '--title', 'Owner forwards the offer', '--details', json.dumps({'sender': 'Dana <dana@example.com>'}),
                '--read', 'full')
S_OWN = str(out['id'])
rc, out, _ = mr('record', '--run', R0, '--channel', 'gmail', '--type', 'message', '--external-id', 'm-in',
                '--title', 'Client writes', '--details', json.dumps({'sender': 'client@example.org',
                                                                   'direction': 'incoming'}), '--read', 'full')
S_IN = str(out['id'])


def new(title, typ='commitment', details=None, src=None, nc='2099-01-01', **kw):
    if typ == 'for_info' and details is None:
        details = {'what_happened': 'x', 'why_it_matters': 'y'}
    if typ == 'decision_needed' and details is None:
        details = {'question': 'x'}
    a = ['new-item', '--run', R0, '--type', typ, '--title', title, '--holder', kw.get('holder', 'me'), '--source',
         src or S, '--quote', 'quote for ' + title, '--details', json.dumps(details or {'text': 'x'})]
    if nc:
        a += ['--next-check', nc]
    if kw.get('due'):
        a += ['--due', kw['due']]
    if typ == 'commitment':
        a += ['--promised-by', 'me']
    return mr(*a)


# ---- 1. what the owner did himself is never "for information"
rc, out, _ = new('You forwarded the offer to the sales team', 'for_info', src=S_OWN)
check('a for-information item about the owner\'s own message is refused', rc == 2 and 'owner did himself' in str(out), out)
rc, out, _ = new('The client sent the signed order', 'for_info', src=S_IN)
check('a for-information item about someone else\'s message is accepted', rc == 0, out)
INFO = str(out.get('id'))

# ---- 2. complete, short, and opens what it asks
rc, out, _ = new('Salary proposal for the team', details={'text': 'See the message of 26 November for the figures.'})
check('a text that sends the owner to a message without giving it is refused', rc == 2 and 'message or file' in str(out), out)
rc, out, _ = new('Salary proposal for the team', details={'text': 'Figures in https://mail.example.com/#all/abc'})
check('the same with the link is accepted', rc == 0, out)
rc, out, _ = new('Status of the bank transfer', details={'text': 'word ' * 120})
check('a details line longer than 400 characters is refused', rc == 2 and 'short lines' in str(out), out)
rc, out, _ = new('T' * 260)
check('a title longer than 240 characters is refused', rc == 2 and 'title' in str(out), out)
rc, out, _ = new('Sign in again to the partner connector so the monthly review can run', 'decision_needed')
check('an item that asks the owner to sign in with no page is refused', rc == 2 and 'open_url' in str(out), out)
rc, out, _ = new('Sign in again to the partner connector so the monthly review can run', 'decision_needed',
                 details={'question': 'Sign in, or stop the review this month', 'open_url':
                          'https://www.google.com/url?q=https://claude.example.com/settings/connectors&sa=D'})
check('with the page it is accepted', rc == 0, out)
LOGIN = str(out.get('id'))

# ---- 3. never ask what a channel shows, never twice
I_Q = str(new('Follow up the client about the order')[1]['id'])
rc, out, _ = mr('ask', '--run', R0, '--question', 'Did you send the reply to the client?', '--source', S, '--quote', 'q')
check('a question asking whether the owner sent something is refused', rc == 2 and 'look it up' in str(out), out)
rc, out, _ = mr('ask', '--run', R0, '--question', 'مسودة الرد على العميل لم تعد في المسودات ولم تُرسل.', '--source', S,
                '--quote', 'q')
check('a question about a draft that is gone is refused (Arabic)', rc == 2, out)
rc, out, _ = mr('ask', '--run', R0, '--question', 'Did you call the bank about the transfer?', '--source', S,
                '--quote', 'q', '--not-in-channels', 'A phone call shows in no channel: no mail, chat or calendar entry.')
check('it is allowed when no channel can show it, saying where it was looked up', rc == 0, out)
OPTS = ['Accept the offer as it is', 'Ask for a lower price first']
rc, out, _ = mr('ask', '--run', R0, '--question', 'The client offers a yearly plan.\nIt needs your decision.',
                '--source', S, '--quote', 'q', '--about', I_Q, '--options', json.dumps(OPTS), '--recommend', OPTS[0])
Q1 = str(out.get('id'))
check('a question about an item is asked', rc == 0, out)
rc, out, _ = mr('ask', '--run', R0, '--question', 'The client offers a yearly plan.\nIt needs your decision.',
                '--source', S, '--quote', 'q')
check('the exact same question is refused', rc == 2 and 'asked before' in str(out), out)
rc, out, _ = mr('ask', '--run', R0, '--question', 'Another question on the same order.', '--source', S, '--quote', 'q',
                '--about', I_Q)
check('a second open question about the same item is refused', rc == 2 and 'still open' in str(out), out)
c = con()
c.execute("UPDATE followup SET status='done' WHERE thing_id=?", (int(Q1),))   # the owner answered
c.commit()
c.close()
rc, out, _ = mr('ask', '--run', R0, '--question', 'One more about the order, please decide.', '--source', S, '--quote',
                'q', '--about', I_Q)
check('a new question about an item whose question was answered is refused', rc == 2 and 'already answered' in str(out),
      out)
rc, out, _ = mr('ask', '--run', R0, '--question', 'One more about the order, please decide.', '--source', S, '--quote',
                'q', '--about', I_Q, '--new-facts', 'The client changed the price on 3 December.')
check('it is allowed with what is new since the answer', rc == 0, out)

# ---- 4. days off
today = datetime.date.today()
sat = today + datetime.timedelta(days=(5 - today.weekday()) % 7 or 7)   # the next Saturday after today
rc, out, _ = new('Check the renewal', nc=sat.isoformat())
nc = con().execute('SELECT next_check FROM followup WHERE thing_id=?', (out['id'],)).fetchone()[0]
check('a next check on a day off moves to the next working day', nc == (sat + datetime.timedelta(days=2)).isoformat(),
      (sat, nc))
rc, out, _ = new('Renewal of the subscription', nc=None, due=sat.isoformat())
check('a due date on a day off is kept as given', con().execute('SELECT due FROM followup WHERE thing_id=?', (
    out['id'],)).fetchone()[0] == sat.isoformat(), out)
brief = subprocess.run([sys.executable, MR, 'brief'], capture_output=True, text=True, env=ENV).stdout
check('the brief marks a due date that falls on a day off', 'day off (sat)' in brief, brief[:300])

# ---- 5. a waiting draft follows its item's title; a wrapped link is stored as its target
I_D = str(new('Ask the team for the contracts')[1]['id'])
tf = os.path.join(F, 'draft.txt')
open(tf, 'w').write('Dear team, please send the contracts.')
rc, out, _ = mr('draft', '--run', R0, '--item', I_D, '--channel', 'gmail', '--kind', 'new', '--recipients',
                '["team@example.com"]', '--subject', 'Contracts', '--text-file', tf, '--mail-draft-id', 'r-1',
                '--link', 'https://www.google.com/url?q=https://mail.example.com/%23drafts/r-1&sa=D')
DR = str(out.get('id'))
lk = json.loads(con().execute('SELECT details FROM followup WHERE thing_id=?', (DR,)).fetchone()[0])['link']
check('a draft link wrapped in a redirect is stored as its target', lk == 'https://mail.example.com/#drafts/r-1', lk)
mr('act', '--run', R0, '--item', I_D, '--action', 'rename', '--params',
   json.dumps({'title': 'Ask the team for the signed contracts'}), '--source', S, '--quote', 'they are signed now')
dt = con().execute('SELECT title FROM thing WHERE id=?', (DR,)).fetchone()[0]
check('renaming the item renames its waiting draft', dt == 'Draft: Ask the team for the signed contracts', dt)

# ---- 6. decision numbers used twice
open(os.path.join(F, 'decisions.md'), 'w').write('- D1 | 2026-01-01 | decision | a\n- D2 | 2026-01-02 | decision | b\n'
                                                 '- D2 | 2026-01-03 | decision | c\n')
mr('verdict', '--run', R0, '--source', S, '--verdict', 'linked')
mr('verdict', '--run', R0, '--source', S_OWN, '--verdict', 'ignored', '--reason', 'own_action: the owner forwarded it')
mr('verdict', '--run', R0, '--source', S_IN, '--verdict', 'linked')
g = gate(R0)
check('the end-of-run check names a decision number used twice', 'D2' in g and 'used for 2' in g, g[-600:])
open(os.path.join(F, 'decisions.md'), 'a').write('- correction 2026-01-04 | D2 | the decision of 3 January is D3\n')
check('a correction line settles it', 'used for 2' not in gate(R0))
rc, out, _ = mr('run-end', '--run', R0)
check('the first run ends', rc == 0, out)

# ---- 7. a session and a scheduled run never hold each other back
rc, out, _ = mr('run-start', '--kind', 'schedule')
R1 = str(out.get('run'))
rc, out, _ = mr('run-start', '--kind', 'session')
check('a session starts while a scheduled run is writing', rc == 0, out)
RS = str(out.get('run'))
rc, out, _ = mr('run-start', '--kind', 'schedule')
check('a second scheduled run is still refused', rc == 2 and 'locked' in str(out), out)
mr('run-end', '--run', RS)

# ---- 8. for-information items close by themselves after two reports
pd = os.path.join(F, 'view', 'pd.json')
rc, out, _ = mr('panel-data', '--out', pd, '--run', R1)
p1 = json.load(open(pd))
info1 = [x for x in p1['for_info'] if str(x['id']) == INFO]
check('the first report shows the for-information item', rc == 0 and info1, out)
mr('run-end', '--run', R1)
rc, out, _ = mr('run-start', '--kind', 'schedule')
R2 = str(out['run'])
mr('panel-data', '--out', pd, '--run', R2)
info2 = [x for x in json.load(open(pd))['for_info'] if str(x['id']) == INFO]
check('the second report shows it again, counting two reports', info2 and info2[0]['shown'] == 2, info2)
mr('run-end', '--run', R2)
rc, out, _ = mr('run-start', '--kind', 'schedule')
R3 = str(out['run'])
mr('panel-data', '--out', pd, '--run', R3)
st = con().execute('SELECT status FROM followup WHERE thing_id=?', (INFO,)).fetchone()[0]
check('at the third refresh it was closed by the program, not shown', st == 'seen' and not [
    x for x in json.load(open(pd))['for_info'] if str(x['id']) == INFO], st)
check('a refresh without a run changes nothing', mr('panel-data', '--out', pd)[0] == 0)
rc, out, _ = mr('panel-data', '--out', pd, '--message', os.path.join(F, 'long.txt')) if open(
    os.path.join(F, 'long.txt'), 'w').write('word ' * 120) else (None, None, None)
check('a run message with a line longer than 400 characters is refused', rc == 2 and 'short lines' in str(out), out)

# ---- 9. the panel: sent after editing, own session, postponed
I_OWN = str(new('Prepare the offer for the hospital', details={'text': 'The offer file is offer_v2.docx'})[1]['id'])
mr('story', '--run', R3, '--item', I_OWN, '--source', S_IN, '--quote', 'Please send the offer by Thursday.')
I_POST = str(new('Renew the passport after the exam')[1]['id'])
later = (today + datetime.timedelta(days=30)).isoformat()
bf = os.path.join(F, 'batch.json')
json.dump({'batches': [{'id': 'b20260201T0900aaaa', 'submitted_at': '2026-02-01 09:00', 'lines': [
    {'item': int(DR), 'action': 'sent_edited', 'reason': ''},
    {'item': int(I_OWN), 'action': 'own_session', 'reason': ''},
    {'item': int(I_POST), 'action': 'postpone', 'date': later, 'reason': ''},
]}]}, open(bf, 'w'))
rc, out, _ = mr('apply-panel', '--run', R3, '--file', bf, '--out', os.path.join(F, 'r1.json'))
L = json.load(open(os.path.join(F, 'r1.json')))['b20260201T0900aaaa']['lines']
check('every line is applied', [x['ok'] for x in L] == [True] * 3, L)
c = con()
check('"sent after editing" records the draft as sent edited', c.execute(
    'SELECT status FROM followup WHERE thing_id=?', (DR,)).fetchone()[0] == 'sent_edited')
check('... and opens an item for Marionette to learn what was changed', L[0].get('follow_up') and 'learn' in json.loads(
    c.execute('SELECT details FROM followup WHERE thing_id=?', (L[0]['follow_up'],)).fetchone()[0])['text'], L[0])
r = c.execute("SELECT status, json_extract(details,'$.closed_as') FROM followup WHERE thing_id=?", (I_OWN,)).fetchone()
check('"own session" closes the item as handed to a session', tuple(r) == ('done', 'handed_to_session'), tuple(r))
fu = json.loads(c.execute('SELECT details FROM followup WHERE thing_id=?', (L[1]['follow_up'],)).fetchone()[0])
ptxt = open(os.path.join(F, fu['session_prompt']), encoding='utf-8').read()
check('... writes the session prompt with the item, its story and its files',
      'Prepare the offer for the hospital' in ptxt and 'Please send the offer by Thursday.' in ptxt and
      'offer_v2.docx' in ptxt, ptxt[:500])
c.close()
rc, out, _ = mr('act', '--run', R3, '--item', DR, '--action', 'learn', '--params', json.dumps(
    {'sent_text': 'Dear team, please send the signed contracts by Thursday.', 'lesson': 'Give the team a deadline.'}))
rc, ls, _ = mr('lessons')
check('a lesson is recorded and listed for the next drafts', rc == 0 and ls and ls[0]['lesson'] ==
      'Give the team a deadline.', ls)
mr('panel-data', '--out', pd, '--run', R3)
p3 = json.load(open(pd))
ids = lambda k: [str(x['id']) for x in p3[k]]  # noqa: E731
check('a postponed item is out of the lists until its date and listed apart',
      I_POST not in ids('on_you') + ids('late') and I_POST in ids('postponed'), {k: ids(k) for k in ('on_you', 'postponed')})
check('the panel lists the session prompt to copy', p3['session_prompts'] and 'Prepare the offer' in
      p3['session_prompts'][0]['text'], p3['session_prompts'][:1])
lg = [x for x in p3['questions'] + p3['on_you'] + p3['late'] if str(x['id']) == LOGIN]
check('a sign-in item opens the page itself', lg and lg[0]['link'] == 'https://claude.example.com/settings/connectors', lg)
c = con()
c.execute("UPDATE followup SET next_check=? WHERE thing_id=?", (today.isoformat(), int(I_POST)))
c.commit()
c.close()
brief = subprocess.run([sys.executable, MR, 'brief'], capture_output=True, text=True, env=ENV).stdout
on_user = brief.split('## ON THE USER')[1].split('## ')[0]
checks = brief.split('## CHECKS DUE')[1].split('## ')[0]
check('the brief keeps a postponed item out of ON THE USER and out of CHECKS DUE',
      f'- {I_POST} |' not in on_user and f'- {I_POST} |' not in checks and 'hidden until' in brief, on_user[:300])
json.dump({'batches': [{'id': 'b20260201T1000bbbb', 'submitted_at': '2026-02-01 10:00', 'lines': [
    {'item': int(I_POST), 'action': 'custom', 'reason': 'Book the appointment for me and tell me the time.'}]}]},
          open(bf, 'w'))
mr('apply-panel', '--run', R3, '--file', bf, '--out', os.path.join(F, 'r2.json'))
mr('panel-data', '--out', pd, '--run', R3)
p4 = json.load(open(pd))
brief = subprocess.run([sys.executable, MR, 'brief'], capture_output=True, text=True, env=ENV).stdout
check('a postponed item the owner then hands to Marionette is never hidden',
      I_POST in [str(x['id']) for x in p4['delegated']] and f'- {I_POST} |' in brief.split('## DELEGATED')[1].split('## ')[0],
      [str(x['id']) for x in p4['delegated']])
mr('story', '--run', R3, '--item', I_POST, '--source', S, '--quote', 'booked for the test')
mr('verdict', '--run', R3, '--source', S_IN, '--verdict', 'linked')
mr('run-end', '--run', R3)

# ---- the page and the programs carry nothing of one owner
page = open(os.path.join(ROOT, 'marionette', 'templates', 'panel', 'panel.html'), encoding='utf-8').read()
check('the page has the new buttons and sections', all(k in page for k in (
    'sent_edited', 'own_session', 'session_prompts', 'due_day_off', 'postponed', 'open_url')))
code = ''.join(open(os.path.join(DB_T, f), encoding='utf-8').read() for f in
               ('mdb.py', 'mrun.py', 'upgrade.py', 'seed_v0.1.py', 'db_usage.md')) + page
code = code.replace('Marionette by Hesham Elmahdy (github.com/heshamfm)', '')
check('no name, company or place of one owner in the programs, the guide or the page',
      not [w for w in ('hesham', 'odootec', 'cairo', 'هشام') if w in code.lower()])

# ============================================================== the upgrade from 1.8.3
HAVE = subprocess.run(['git', '-C', ROOT, 'cat-file', '-e', '55bb09f^{commit}'], capture_output=True).returncode == 0
if not HAVE:
    print(' ~ upgrade checks skipped: release 1.8.3 (55bb09f) is not in this copy of the repository')
else:
    G = tempfile.mkdtemp(prefix='m183_')
    os.makedirs(os.path.join(G, 'tools'))
    os.makedirs(os.path.join(G, 'db'))
    for n in ('mdb.py', 'mrun.py', 'schema_v0.1.sql', 'seed_v0.1.py', 'migrate.py', 'upgrade.py', 'db_usage.md',
              'drive_files.py', 'doors/brief.py', 'doors/run_gate.py', 'doors/build_status.py'):
        blob = subprocess.run(['git', '-C', ROOT, 'show', f'55bb09f:marionette/templates/db/{n}'],
                              capture_output=True).stdout
        open(os.path.join(G, 'tools', os.path.basename(n)), 'wb').write(blob)
    code = ("import sys, json\nsys.path.insert(0, sys.argv[1])\nimport mdb\n"
            "d, me, mar = mdb.init(sys.argv[2], 'Old Owner', 'old@example.com', timezone='UTC')\nprint(mdb.VERSION)\n")
    p = subprocess.run([sys.executable, '-c', code, os.path.join(G, 'tools'), os.path.join(G, 'db', 'marionette.db')],
                       capture_output=True, text=True)
    check('a 1.8.3 installation is built', p.returncode == 0 and p.stdout.strip() == '1.8.3', p.stderr or p.stdout)
    json.dump({'mode': 'live'}, open(os.path.join(G, 'state.json'), 'w'))
    open(os.path.join(G, 'runs.log'), 'w').write('')
    UP = os.path.join(DB_T, 'upgrade.py')
    rc, out, _ = run([UP, '--followup', G, '--check'])
    acts = {f['file']: f['action'] for f in out.get('files', [])} if isinstance(out, dict) else {}
    check('check: reads it as 1.8.3 and replaces the published copies, nothing kept as changed',
          rc == 0 and out['installed'] == '1.8.3' and acts.get('mrun.py') == 'replace' and
          'keep_changed' not in acts.values(), out)
    check('check: proposes the rules of 1.9 for the owner\'s manual',
          any(x.endswith('1.9.md') for x in out.get('rules_to_propose', [])), out.get('rules_to_propose'))
    rc, out, err = run([UP, '--followup', G, '--apply', '--approval', 'yes, upgrade'])
    check('apply succeeds', rc == 0 and out.get('applied'), (out, err))
    g = sqlite3.connect(os.path.join(G, 'db', 'marionette.db'))
    check('apply: the release is recorded and the new permissions exist',
          g.execute("SELECT value FROM meta WHERE key='marionette_version'").fetchone()[0] == mdb.VERSION and
          g.execute("SELECT count(DISTINCT action) FROM action_rule WHERE action IN ('auto_close','learn')").fetchone()[0] == 2 and
          g.execute("SELECT count(*) FROM action_rule WHERE scope='draft' AND action='mark_sent_edited' AND "
                    "actor='user'").fetchone()[0] == 1)
    rc, out, _ = run([UP, '--followup', G, '--check'])
    check('a second check finds it up to date', rc == 0 and out.get('up_to_date'), out)
    rc, out, _ = run([UP, '--followup', G, '--undo'])
    check('undo puts 1.8.3 back', rc == 0 and sqlite3.connect(os.path.join(G, 'db', 'marionette.db')).execute(
        "SELECT value FROM meta WHERE key='marionette_version'").fetchone()[0] == '1.8.3', out)

bad = [r for r in res if not r[1]]
for name, good, info in res:
    print((' - ' if good else ' X ') + name + ('' if good else ' => ' + info))
print(f'bad {len(bad)} of {len(res)}')
sys.exit(1 if bad else 0)
