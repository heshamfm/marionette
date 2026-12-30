# Changelog

## 1.9.4 (2026-12-30)

### Why this release exists

Four things the auditor of the first installation found on 30 December 2026, approved by its owner the same day:

- A scheduled run stopped a few minutes after it started, on 11 and on 26 December. The next run closed it as stale and
  told the owner nothing: he had no report for that time and did not know why.
- Seven spam messages left the moderation queue of a group before a run could mark them. "spam" would say they were marked,
  `unreadable` refuses a source that already has a verdict, so they stood first in every end-of-run check, for good.
- The instructions named the panel's database tool "ArtifactData", and cloud sessions name it otherwise. On 27 December a
  run took it for absent, and 24 batches the owner had sent from the panel waited until the evening.
- "Start a new session on it" always told the run to create a scheduled task, after the owner had decided that such
  sessions are opened in his browser.

### What changed

- `run-start` names interrupted scheduled runs, and the end-of-run check of the next scheduled run prints them right under
  its first line, so the owner reads it first: when the run started, its last write, what it had recorded.
- A verdict code `spam_gone`, accepted only for a source that was `spam_unmarked`, and only with the place and where it was
  looked for. The end-of-run check names it once.
- db_usage.md, the skill and the prompt of the periodic run name the artifact database tools by both names, and no tool is
  written as absent before it was searched for by name.
- state.json `"new_session": "browser"`: the item opened for Marionette tells the run to open the session in the owner's
  browser, and the prompt needs no file on the computer. Without the setting nothing changes.
- A test of the move to the database failed when it ran after 07:30 in its time zone, because a job was then due. It now
  records why the job was not run, as a real run would.

### Upgrading

`upgrade.py --check`, then `--apply`: mdb.py, mrun.py, upgrade.py and db_usage.md are replaced. No type, no permission line
and no data step is added. After it: publish the panel page of 1.9.4, save the skill of 1.9.4, and add the tool names to
the prompt of the periodic scheduled task. The rules proposed are in `templates/db/upgrades/1.9.4.md`.

## 1.9.3 (2026-12-28)

### Why this release exists

Asked by the owner of the first installation on 27 December 2026, reading his panel:

- "Some of the tasks on the dashboard are actually duplicates. I find it written in one way, and then I find another
  task written in another way. There should be an option to say that this is a duplicate, and I don't need to say what
  it is duplicated with." The panel had no such button, and the door let Claude merge two items only when both rested
  on the same source, which two versions of one promise from two meetings never do.
- "There should be a button to say, create a new Claude Cowork session and start working on this. I might write in
  the remarks what exactly I need. If I don't write anything, then you should judge what that new session should do."
  The panel could only close an item and hand him a prompt to paste himself.

### What changed

- Panel: a "Duplicate" button on every item the owner can act on. No text is needed. `apply-panel` opens an item for
  Marionette (tag "[duplicate]"); the run finds the twin with the new `mrun.py duplicates --item I` (open items with
  the same counterparty or the most words in common, best first), keeps the fuller story, writes both versions in it,
  and merges the other. If no candidate is clearly the same promise, it hands the item back with the closest ones.
- The door lets Claude merge two items from different sources while the owner's "duplicate" item on one of them is
  open. Otherwise the 1.9.2 rule stands (same source only).
- Panel: a "Start a new session on it" button. The remark is optional. The program writes the session prompt with a
  section on what the owner asked, or, when he wrote nothing, that the session decides the most useful next step
  itself, and the rules it works by (drafts only, the owner's hard limits, record on the item). The run starts the
  session as a one-shot scheduled task; when it cannot (the tool is missing, refused or waits for approval), it hands
  the item to the owner with the prompt's path, and the panel shows the prompt with its copy button.

### Upgrading

Run the upgrade: it replaces the programs; no permission line or data changes. Then publish the panel page of 1.9.3 to
the same link and give the owner the skill of 1.9.3.

## 1.9.2 (2026-12-26)

### Why this release exists

Found in the first installation between 13 and 26 December 2026, by its auditor and its owner:

- The panel page could not be refreshed in full from 13 December: its data had grown to about 300 KB, over the 256 KiB
  limit of the page's document, because about 200 items were waiting on others. Runs sent a few sections by hand, so
  the owner read old lists.
- A scheduled run left five channels and 115 checks, and its message carried no end-of-run check, so the owner saw
  none of it. Nothing in the program asked for the check.
- A run left three due jobs, and another put one off for "the capacity of this run", a reason the time filter did not
  know.
- The owner restarted a job he had stopped for a week, and the program listed the five periods of the pause as late.
- A script run twice by mistake opened three items twice, and a duplicate for-information item could not be closed.
- `README.md` still said 1.8.3 two releases later, and the panel wrote "1 days ago" and, in Arabic, the wrong form of
  "days" for most numbers.

### What changed

- `mrun.py panel-data` always writes data that fits (240 KiB at most, compact). It shortens first what does not wait
  for the owner, then leaves out the farthest of those items if it must, prints what it did (`shortened`, `omitted`),
  and the page says so in the same section. What waits for the owner is never left out.
- `mrun.py run-end` refuses to end a scheduled run whose `gate` did not run (new door action `note_gate`), and prints
  when the check ran and how many violations it found.
- `mrun.py gate` names every job that was due when a scheduled run started and was not run. New `mrun.py job-skip`
  records the tool, page or permission that failed. "Capacity" joins time, length and consumption among the refused
  reasons, for channels too.
- New `mrun.py job-pause` and `job-resume`. A resumed job owes nothing for the periods of the pause; a period due
  before the pause and never done is named.
- `mrun.py new-item` refuses an item already open with the same title, holder and source. A for-information item can be
  merged into the one kept; for Claude, only when both rest on the same source.
- Panel: days are counted in correct English and Arabic, and counts in Arabic no longer disagree with their noun.
- A test fails when `README.md`, the skill, the page and the programs do not name the same release.

### Upgrading

Run the upgrade: it replaces the programs and adds three permission lines; no data is changed. Then publish the panel
page of 1.9.2 to the same link and give the owner the skill of 1.9.2. A run card that ends a run without the check must
run `gate` before `run-end`.

## 1.9.1 (2026-12-06)

### Why this release exists

The auditor of the first installation found, two days after 1.9 was installed:

- The panel page was still on 1.8.3: the upgrade replaced the programs, but publishing the page is a step outside
  them, and nothing named it. The owner did not see the buttons 1.9 added.
- The skill of 1.9 in the repository had lost the session rule the owner set on 29 November ("If you have a task, do
  it, instead of letting me know that I told you to do it"): it lived only in his saved copy of the skill.
- A periodic run that started late read one channel of fourteen and recorded the other twelve as "read in part",
  wording the reason so that the time filter of 1.6 did not catch it. None of the twelve had been opened.
- 296 sources had waited without a verdict, some since the move to the database; the end-of-run check named them as
  a note, which no run acted on.
- A status page built at 17:11 said its live check was at 17:30, and the run message named times after the run
  ended: times typed by the run, not taken from the clock.

### What changed

- `mrun.py skip` refuses `partly_read` for a channel nothing was recorded from in the run, and the end-of-run check
  names such a channel as a violation ("not opened"), whatever the words of the reason.
- The end-of-run check names as a violation every source that has waited more than 7 days without a verdict (read it
  in full and decide it, or close it with `unreadable`).
- `mrun.py status` refuses a live check timed after the clock; `run-end` prints when the run started and ended.
- `panel-data` writes the release of the programs into the page's data; the page carries its own release and warns
  the owner when the two differ.
- `upgrade.py --check` and `--apply` list `after_upgrade`: the steps outside the programs (publish the panel page to
  its link, give the owner the skill of the same release).
- The skill: a session does every item delegated to Marionette and every due task first, then reports the results;
  after an upgrade it does the `after_upgrade` steps.

### Upgrading

Run the upgrade (programs only; no data change), publish the panel page of 1.9.1 to the same link, and give the
owner the skill of 1.9.1. From the upgrade on, the end-of-run check names the week-old sources until each is decided.

## 1.9 (2026-12-04)

### Why this release exists

Between 27 November and 3 December 2026 the first owner wrote his remarks on the panel, item by item. They come down to
a few faults that rules alone had not stopped:

- Marionette asked him what he had done ("did you send it?", "the draft is gone from your drafts"), although it reads
  his mail: "You shouldn't ask me what I did. You should check the email"; and asked again what he had answered: "This
  is a duplicate. I already answered this."
- It told him back what he did himself, as items to mark seen: "If I am the one who did the action, you don't need to
  tell me what I did."
- Texts sent him to "the message of 26 November" without giving it ("I'm not a computer here. You should give me all
  the information"), came as long paragraphs, and asked him to sign in without opening the page ("If you want me to log
  in, then open them").
- A check date fell on a Saturday; an item he postponed kept appearing; a long session kept a periodic run from
  starting.
- The panel had no way to say "I sent it after editing", and no way to say "I follow this in its own session" and get
  the prompt for that session: "add a button that closes the topic in Marionette and provides a prompt to take it to its
  own Cowork session."
- For-information items stayed open until he pressed "seen": he chose that they close by themselves after appearing
  twice, unless he presses sooner.
- One decision number was given to two decisions.

As in 1.8, each fault gets a guard in the program, so a busy run cannot skip it.

### What changed

- `mrun.py ask` refuses a question about what the owner did that a channel shows (with `--not-in-channels` when none
  can), the same question twice, and a second question about an item whose question was answered (with `--new-facts`
  when something is new). One open question per item.
- `mrun.py new-item` refuses a for-information item whose source is the owner's own action; refuses a text that refers
  to a message or file without giving it, a title over 240 characters, a details line over 400; and an item asking the
  owner to sign in or open a page without `open_url`. Titles given to `rename` and `hand_over` are checked too, and
  `panel-data --message` checks the run message.
- The door moves a next check that falls on a day off to the next working day (a due date is never moved); the brief
  and the panel mark a due date on a day off.
- A postponed item (deferred, due in the future) is out of ON THE USER, CHECKS DUE and the panel's lists until its date,
  and listed apart.
- `run-start`: a session and a scheduled run never hold each other back; two scheduled runs still never overlap.
- Panel: "I sent it after editing" (door action `mark_sent_edited` by the owner; an item for Marionette to compare the
  sent text and record a lesson with the new action `learn`; `mrun.py lessons` lists them); "I follow it in its own
  session" (the item closes, `closed_as: handed_to_session`; the program writes the session prompt to
  `outputs/<time>_session_<item>.md`, the panel lists it with a copy button; `mrun.py session-prompt` writes one on
  request); postponed items in their own collapsed section; a day off marked; a page to open shown as a button;
  for-information items show how many reports they appeared in.
- `panel-data --run R` records each for-information item as shown, and closes (new action `auto_close`) one already
  shown in two earlier reports.
- A waiting draft's title follows its item when the item is renamed or handed over. A draft link wrapped in a
  `google.com/url` redirect is stored as its target.
- The end-of-run check names a decision number used twice in decisions.md until a correction line names it. Being shown
  in a report no longer counts as handling an item's check.
- `upgrade.py`: the hashes of 1.8.3 and the rules of 1.9 to propose (`upgrades/1.9.md`).

### Upgrading

Replace the skill folder, run the upgrade (programs and three permission lines; no data change), publish the page
again, and pass `--run` to every `panel-data` of a periodic run. The guards apply from the upgrade on.

## 1.8.3 (2026-11-29)

### Why this release exists

The first two batches applied by 1.8.2 showed two rough edges. The owner pressed "done" on an item a run had already
closed after seeing his mail sent, and the page showed "not applied" in red. And the remark with it was one of the
page's ready phrases ("I did it myself"), which 1.8.2 would have turned into an item for Marionette to read.

### What changed

- `mrun.py apply-panel`: a closing button on something already closed is answered `already`, never refused; words
  typed with it are still read. A remark the page marks as a ready phrase (`canned`) opens no item.
- `panel.html`: marks a remark picked from the ready phrases; typing in the box clears the mark.
- `upgrade.py`: the hashes of 1.8.2.

### Upgrading

Replace the skill folder, run the upgrade (programs only, no data change), and publish the page again.

## 1.8.2 (2026-11-29)

### Why this release exists

On 29 November 2026 the first owner sent 24 instructions from the panel in one afternoon. The run reported all of
them done. Four were not: an invitation he had asked to be sent was not sent; a minutes email he asked for was left
"for the next run"; a question he asked was answered as a different question; and an answer he gave by its option
letter, whose option asked for three pieces of work, was recorded as a decision and closed. A search of every batch
since the panel started found two older answers closed the same way ("give me the link", "make a report only"). The
same afternoon the page asked him whether he had sent drafts that the run could have looked up, and showed a draft
with no way to open it, so he concluded it did not exist.

A rule already asked the run to read every answer and open an item for what it asked. It was a sentence, and a busy
run skipped it. His answer to the fix was: "Did you prevent them from happening again?" So the guard is now in the
program, as in 1.8.

It also publishes two changes that ran as a trial in that installation since 27 November, so the installation is a
published release again: every remark on the panel is optional, and a file named in an item shows where it is.

### What changed

- `mrun.py apply-panel`: every answer to a question, and every remark the owner typed beside done, strike, not
  needed, seen, note, postpone, sent as is or discarded, opens an item held by Marionette, next check today, quoting
  the owner's words. An answer's item carries the question, so an option letter is read as the whole option. Opened
  once, also when a batch is applied again; the line's result names it (`follow_up`).
- `mrun.py gate` and `run-end`: the end-of-run check names every item the panel gave to Marionette in this run (a
  delegation, instructions, an answer, a remark) on which the run recorded nothing afterwards, and a scheduled run
  cannot end while one is left. Recording what was done, or what remains and why, is what frees it.
- Drafts: `draft --link` keeps the link the mail tool returned; `draft-check` records that a run looked a waiting
  draft up in its channel and found it still there; the end-of-run check names every waiting draft the run did not
  look up; `panel-data` gives each draft its link and the time and result of the check. New permission line: draft,
  check (Claude and the program, never in the owner's name).
- `panel.html`: a draft shows "Open the draft" and what the last run found, and says the two buttons are only for
  correcting it. Every remark is optional. A file named in an item shows its path with a copy button, and its Drive
  copy when one exists.
- Questions: the page lists a question's options one per line, marks the recommended one, and always offers "none
  of these: I will write my own answer", so the owner is never forced to pick an option that does not fit. `mrun.py
  ask` refuses options that are bare letters, a recommendation that is not one of the options, and a question
  written as one long paragraph (the first owner: "sometimes it's neither ... then I'm forced to select one of
  them"; "not giving me the choice as a very long paragraph").
- `mrun.py panel-data`: each item lists the files named in it with their path on the computer and their Drive copy.
  New program `drive_files.py`: which named files have no Drive copy yet, and the register of copies.
- `SKILL.md`: a scheduled run applies an upgrade only where the owner's manual allows it; otherwise it describes
  the upgrade in its message and waits. The auditor checks for changed programs with the published copy, never with
  the installed one. After an upgrade that changed the page, the page is published again to the same link.
- `upgrade.py`: the hashes of 1.8.1, and of the trial files, so both are replaced like any published copy.
  `upgrades/1.8.2.md`: the rules proposed for the owner's manual.

### Upgrading

Replace the skill folder. `upgrade.py --check` shows what would change; `--apply` adds two permission lines and
changes nothing else in the data. Publish the new `panel.html` to the panel's link. Items the panel closed before
the upgrade are not reopened: read the applied batches of the page once and act on any answer or remark that was
closed without being done.

## 1.8.1 (2026-11-26)

### Why this release exists

The author's own installation was found running programs that matched no published release. Since the move to the
database, fixes had been made directly in the installation and written for the repository later, or not at all. Such
an installation cannot be upgraded (the upgrade refuses changed core programs) and silently stops receiving fixes.
Two features existed only there.

### What changed

- `mrun.py`: the brief section CHAT CHECK lists the items whose next step is the owner's and that rest on a chat; the
  run opens those chats (when they show no unread messages) and looks for the owner's answer. The end-of-run check
  lists, from every run, spam the owner's rules cover that could not be marked (verdict code spam_unmarked).
- `SKILL.md`: the programs are never edited in an installation; every change is made in the repository, released and
  reaches installations by the upgrade; owner-specific values live in settings and the owner's files. The auditor
  checks with `upgrade.py --check` that the installation's programs are a published release.
- `upgrade.py`: the hashes of 1.8, so a 1.8 installation is recognised.
- A section that asked the owner once whether a late item resting on no mail was already done was not carried over:
  the panel lets the owner close any item directly.

### Upgrading

Replace the skill folder. The next session or run upgrades the installation from 1.8; nothing in the data changes.

## 1.8 (2026-11-25)

### Why this release exists

The author's auditor found ten faults in three days of runs on 22 to 25 November 2026, fixed each one, and the owner
answered: "fixing is not enough. We have to prevent it from happening again." Several had been fixed before and came
back, because the fix was a sentence in a rule that the next run did not follow. Each fault below now has a guard in
the program, so no run can skip it:

1. **Checks moved in bulk.** The rule of 1.7 says every check that comes is handled in that run. Three runs in a row
   "handled" about 100 checks each by one mailbox search and one quote, then moved every next check to the next day,
   where the same thing happened again. No item was looked at.
2. **The same story line twice.** A run that repeated a step wrote 8 identical lines into one item; 47 such lines sat
   in 33 items. The program had no way to remove one line, and nothing may be deleted.
3. **"For information" items that asked something.** Items typed "for information" carried a question to the owner
   ("should we reply to this review?"), and items that asked nothing stayed open and were counted late.
4. **A scheduled run that never happened.** After the scheduled tasks were recreated, one run left no trace at all;
   it was noticed two days later, by the auditor.
5. **Sources read in part and never finished.** 51 sources had been read only by their subject line, some for three
   days, including money transfers; each run's end-of-run check counted only its own.
6. **Rule decisions that did not name their file.** Five decisions, two of them missed by the auditor itself.
7. **The same promise in two items**, found only when the second was closed.

The release also brings the panel the owner asked for: "an interactive window where I can simply check things done,
write the reasons, or read the remarks beside them".

### What changed

- `mdb.py`: a story line identical to one the item already has is never written again, whatever the path. A
  duplicate is marked retracted, never deleted (`retract_evidence`): the line stays, its full text goes to the audit
  trail, and every view hides it. One quote may move the next check of at most 3 items in a run.
- `mrun.py`: for-information items are never late and never on the owner's list; `new-item` refuses one held by the
  owner that holds a question, and names the open items with the same counterparty. `run-start` names the scheduled
  runs of the last 48 hours that did not happen or started late (state.json `periodic_schedule`). The end-of-run
  check also counts for-information items left open, sources left unclassified by earlier runs, rule decisions without
  their file, and notes sources read in part for more than 48 hours. `run-end` refuses, for a scheduled run, while a
  source has had no verdict and no reason for 48 hours. `unreadable` closes a source that still cannot be read on a
  second attempt. `panel-data` and `apply-panel` serve the panel; the brief lists items DELEGATED TO MARIONETTE.
- `templates/panel/panel.html`: the panel page, in English or Arabic, right to left when Arabic, readable on a phone.
  Each item offers the actions the database allows in the owner's name; quick postpone times follow the owner's zone
  and working week; what was submitted leaves its section at once and shows under "Done today" with its result, and a
  line not yet applied can be undone.
- `upgrade.py`: the 1.8 data step marks existing duplicate story lines retracted, dates the new guards from the
  upgrade (so they judge only what comes after it), and creates the Marionette party if an installation lacks it.
- `SKILL.md`, `db_usage.md`, `upgrades/1.8.md`: the panel, the guards, delegated items, and the auditor's new rule: a
  fix is finished only with the measure that stops the fault coming back.
- `tests/test_release_1_8.py`: 33 checks, including the upgrade of a real 1.7 installation.

### Upgrading

Replace the skill folder with this one. The next session or scheduled run finds the installation older than 1.8 and
upgrades it as before (full copy first, `upgrade.py --undo` to go back), then shows the owner the rules proposed for
the manual. The panel is optional: the skill offers to set it up, and nothing changes in the messages until the owner
has tried it and agrees. To use the missed-run guard, add `periodic_schedule` to state.json with the times of the
periodic task.

## Test setup (2026-11-23, no change to the programs)

The first test run of 1.7 on GitHub failed on Python 3.9 only, before any test ran: GitHub's
`ubuntu-latest` runner had moved to Ubuntu 26.04, which offers no Python 3.9. Python 3.10 to 3.13
passed every test. Marionette promises Python 3.9 or later, because that is the version macOS
ships, so dropping 3.9 from the tests was not an option. The workflow now runs on `ubuntu-24.04`,
which offers every version in the matrix, with a comment saying why. Installations in use need
nothing: no program or data changed.

## 1.7 (2026-11-22)

### Why this release exists

Four problems were found in the author's installation on 21 and 22 November 2026. Three of them
can happen in any installation, and one more problem sat behind all of them: until now a fix
reached only new installations. Every earlier "Upgrading" note asked the owner to copy files by
hand, and none could repair data the old programs had left wrong.

1. **An item handed over still looked like the owner's.** The owner sent a contract to a colleague
   for review, and the run recorded the hand-over. Two days later the run's message listed the same
   contract under "waiting for you, due today". The hand-over had changed only who holds the next
   step: the title still said "asks you to review", the type still read "reply needed from me", and
   the old date stayed. The message was built from the date, not from who holds the step.
2. **Checks that came were never done.** Of 138 open items, 84 had a next check in the past, most
   of them five days old, and 12 had no date at all. Every brief marked them "CHECK DUE", but no
   step said what a run does then, so nothing happened, and items waiting on other people were
   never chased.
3. **A problem reported was saved in a shorter text than the one shown.** The owner asked a session
   to report two problems to the auditor. The session saved a short description and showed the
   owner a much longer text "ready to copy". Nothing made the saved text complete, nothing let a
   session add to an issue, and nothing said that what the owner is shown as saved must be what is
   saved. The issues register itself existed only in the author's installation.
4. **A rule was carried out with a condition its owner never stated.** (Specific to the author's
   rules, so not published as a rule; the general lesson is.) A spam rule was implemented with an
   extra precondition the owner had not said, and a real case slipped through it.

### What changed

- **Upgrade for installations already in use** (`templates/db/upgrade.py`, new). `--check` reports,
  file by file, what would change and changes nothing. `--apply` copies the database and programs
  first into `archive/upgrade_<from>_to_<to>_<time>/`, replaces only the program files that are
  exactly a published copy (a file the owner changed is kept, and the new one put beside it as
  `<name>.new-<release>`; if one of the core programs that only work together was changed, it changes
  nothing and the owner decides), adds new types and permission lines without removing or changing any,
  applies the data fixes of each release in order through the database program (so each one is in
  the history of changes), and records the release in the database (`meta marionette_version`),
  `state.json` and `runs.log`. `--undo` puts everything back and moves the upgraded database aside.
  It refuses while another run is writing (`--run R` names the caller's own run). If it stops half way,
  it says so, and `--undo` puts back the copy taken before it. The skill runs it at the start of any session or run that
  finds an older installation, and tells the owner what changed and how to undo it.
  `mrun.py version` prints the release.
- **Hand-over** (`mdb.py`): handing an item over now requires its new title (written for the new
  holder) and its dates in the same action. "Reply needed" and "decision needed" name the holder
  when it is not the owner. The brief has a section ON THE USER, the only list a message may show
  as waiting for the owner. The status page says who holds each late item. Items can be renamed
  (`act --action rename`) with the source that changed the title.
- **Dates and checks due** (`mdb.py`, `mrun.py`): an open item can no longer lose its last date, and a
  conversion or a reopening cannot leave one without a date.
  The brief lists every check that came (CHECKS DUE). The end-of-run check now names, as a
  violation, every check the run left unhandled (handled = anything the run recorded on the item) and
  every open item with no date. A story line is now written to the history of changes with its run,
  like every other change. The move from
  files gives undated items a next check on the day after the move, and the upgrade does the same
  for existing databases.
- **Issues register** (`mrun.py`, `seed_v0.1.py`): a new type, issue (reported, in progress,
  resolved), for problems in how Marionette itself works. `issue-new` takes the parts of one fixed
  template (what happened; what was found, quoting the sources; the owner's words, required when
  the owner reported it; what is asked) and builds the text itself, always adding the step "find
  the similar cases and fix them all"; it refuses a missing part. `issue-append` adds text word for
  word; `issue` prints an issue exactly as stored; `issues` lists them; the brief shows the open ones.
- **The undo of the move from files** counts the changes made after the move by the last change of
  the move, not by time: two changes in the same second were missed.
- **A source read in part can be read in full later** (`mrun.py record --read`): fixed earlier in
  the author's installation and not published until now.
- **Rules** (`SKILL.md`, `templates/setup.md` for new installations, `templates/db/upgrades/1.7.md`
  proposed to existing owners): who holds the next step decides what waits for the owner; a
  hand-over rewrites the item; every check that comes is handled that day; what the owner is shown
  as saved is printed from where it is saved; problems go to the issues register in its template;
  a rule is carried out in the owner's words, with no condition added.
- **Project**: tests for all of the above, including an upgrade of a real 1.6 installation rebuilt
  from this repository's history (`tests/test_release_1_7.py`); the tests run on every push on
  Python 3.9 to 3.13; `CONTRIBUTING.md`; an issue template.

### Upgrading

Replace the skill folder with this one. The next session or scheduled run finds the installation
older than 1.7 and upgrades it as described above, then shows the owner the rules proposed for the
manual. Nothing is lost: everything is copied first, and `upgrade.py --undo` goes back. An
installation still on files is not touched; it moves to the database as before, and the move now
includes these changes.

## 1.6 (2026-11-20)

### Why this release exists

Two problems happened in the author's own installation after 1.5 was published, and both
can happen in any installation.

1. Two sessions drafted the same meeting follow-up 4 minutes apart. Each one checked for
   an existing draft, found none, and created its own. A check before creating a draft is
   not enough when two sessions check at the same moment.
2. A scheduled run left a channel unread and gave "not enough time" as its reason. The
   end-of-run check accepted it, because the reason code looked valid. A channel that is
   left unread to save time is exactly the kind of gap Marionette exists to prevent.

### What changed

- `SKILL.md`: before creating any mail draft, the session checks existing drafts (whoever
  made them), sent mail, the thread and the inbox for the same purpose. Right after
  creating a draft, it lists the drafts again; if another draft for the same purpose has
  an earlier draft id, it discards its own new draft at once and says so. The check after
  creating is what leaves only one draft.
- `templates/db/mrun.py`: `skip` refuses any reason that rests on time, length or
  consumption (in English or Arabic). A run may leave a channel unread only for a real
  reason: the tool is missing, the page did not open, permission was refused, the channel
  is not due yet, or it was read in part with what remains named.

### Upgrading

Replace the skill folder with this one. For an installation already on the database, copy
`marionette/templates/db/mrun.py` over `followup/tools/mrun.py`. Nothing else changes and
nothing in the database is touched.

## 1.5 (2026-11-18)

### Why this release exists

Version 1.4 was incomplete, and should not have been published as it was. It taught the
skill how to behave when an installation keeps its memory in a database, but it did not
include the database program, and it offered no way to move an existing installation to
it. Its changelog said so in one line, but that was not enough: anyone reading "adds
installations that keep their memory in a database" would expect to be able to use one.
Nobody outside the author's own installation could. This release ships what 1.4
promised.

### What changed

- The database programs are now in `marionette/templates/db/`:
  - `mdb.py`, the only program that writes the memory. It checks who may do each action
    (the owner, Claude or the program), refuses with a reason, records every change in a
    history that cannot be changed or deleted, and never deletes anything. An action in
    the owner's name needs the owner's own words, quoted from a session.
  - `mrun.py`, what every run and session uses: the brief, the status page, the
    end-of-run check, and one command for each thing a run records.
  - `schema_v0.1.sql` and `seed_v0.1.py`: the tables, the types of things and the
    permission rules.
  - `db_usage.md`: for each step the files version did by editing a file, the command
    that does it now.
  - `doors/`: `brief.py`, `run_gate.py` and `build_status.py` keep their names and
    commands, and read the database.
  - `migrate.py`: the move from files to the database.
- The owner's settings are no longer fixed in the programs: time zone, working days,
  the first day of the week (used for weekly jobs) and the language of the brief, status
  page and end-of-run check (English or Arabic) come from `state.json` when the database
  is created.
- Setup creates new installations on the database (step 4b). If Python 3.9 or later
  with `sqlite3` is missing, it stays on files and can move later.
- The move has two steps. The check changes nothing in the installation and reports
  what it found and carried over, what does not fit, and every choice it made. The apply
  runs only after the owner approves, refuses while a run holds the lock or while
  anything does not fit, moves the old files unchanged into `archive/before_db_<date>/`,
  and leaves a read-only note at each old path. `--undo` puts the files back; nothing
  is deleted in either direction.
- The move never guesses: a type or status in the owner's own words is given its
  meaning with `--map`, and a job schedule it cannot read must be rewritten in a fixed
  form. Choices it does make (for example, a reminder with no date becomes due at the
  moment of the move, so it is shown at once, as before) are listed in the report.
- Two new tests: `tests/test_db_door.py` and `tests/test_db_move.py`.
- Files that a test run had created by mistake (`__pycache__`) were removed from the
  repository, and a `.gitignore` keeps them out.

### How it was tested

- The 204 checks of the database program, and 51 checks of the move: a check that
  changes nothing, an apply, an undo and a second move, the refusals, a new Arabic
  installation with a Sunday-to-Thursday week, and the brief, status page and
  end-of-run check after the move.
- A check, apply and undo on a copy of the author's own installation from before its
  move: 393 items, 524 reading lines, 48 drafts, 42 reminders, 8 questions and 11 jobs.
  Every item, draft, question and reminder was carried over. The trial found two faults,
  both fixed before release: the same email thread listed twice in the reading register
  was refused the second time (it is now recorded once), and a loose reading of job
  schedules read "Sun-Thu 07:30" as a weekly job on Thursday (schedules are now read
  strictly, and anything else is reported, not guessed).

### What did not change

The rules: what becomes an item, the late rule, the closed list of reasons to ignore
something, the limits on sending and deleting. Installations that have not moved keep
working on files exactly as before.

## 1.4 (2026-11-18)

### Why this release exists

The owner's own installation moved its memory from plain files to a single database
file, with one program that every run and session must write through. The skill still
described only the files. A session that followed the skill to the letter would have
tried to write an item, a draft or a question into files that are now read-only, and
what was agreed in that session would not have been saved.

### What changed

- A new short section, "Where the memory is kept". An installation keeps its memory in
  plain files (still the default that Setup creates) or in a database.
- When the installation holds `tools/db_usage.md`, the memory is the database that file
  names, and every read and write goes through the program it names. The old files
  (items, index, drafts, questions, reminders, the reading register, and the watermarks
  and lock in `state.json`) become read-only history.
- Wherever the skill names one of those files, the same step is done through the
  database instead. If the program refuses an action, its reason is followed; nothing
  is written around it.

### What did not change

Installations that keep their memory in files work exactly as before. Setup still
creates files. The database program itself is not part of this repository.

## 1.3 (2026-11-13)

### Why this release exists

A reader asked in public: what happens to the original task when the promise changes in
a later meeting? The intended answer was "the record is updated". A review of the
published text showed that nothing guaranteed it:

- An item's key comes from its source. A later meeting is a new source, so a run could
  open a second item for the same promise, and the first one would then show as late
  against a date that no longer applied.
- Only Story lines were protected from being overwritten. Nothing said the old wording
  must be written down before the item was changed.
- Nothing said what to do when it is unclear whether the new terms replace the old
  promise or add a second one.

### What changed

- A promise that changes belongs to the item that already carries it, whatever source
  the change came from. No second item is opened.
- The change is written first as a Story line with both versions, the source and the
  date. Only then are "Needed", the title and the deadline updated. The old version
  always survives.
- When it is not certain that it is the same promise, nothing is merged or overwritten:
  both items stay open and the owner gets one question that states both in full.
- The auditor lists open items with the same counterparty and an overlapping subject,
  and raises each pair as a question with a proposal to merge. It never merges.

To update an existing installation: replace the skill, and add the paragraph "A promise
that changes" (section 3) and the auditor's new check (section 6) from
templates/setup.md to your MANUAL.md.

## 1.2 (2026-11-13)

### Why this release exists

A paid survey invitation with a same-day bonus reached the author's mailbox. A scheduled
run read the message in full, labelled it, marked it read, archived it, and told the
owner nothing. The reminder the next day went the same way. The owner found out two days
later, when he asked why nothing had come of it.

Two things had gone wrong, and neither was a reading problem:

- A quick housekeeping step archived that kind of mail first and was told to stay
  "light", so the part of the rule that said "report what needs the owner" was never
  reached. Reading a message is not handling it.
- When the owner sent his reply to the invitation, no item was opened to wait for the
  answer. So when the answer came, nothing connected it to an open matter.

A check of the inbox the same week found three more messages that runs had read and
never tied to anything.

### What changed

- Everything is tied to something. Whatever a run reads ends with one line in
  data/disposition.tsv: linked to an item, or ignored for a reason from a short closed
  list. What has neither is shown to the owner in every message until it is classified.
- Record first, archive last. Nothing is marked read, labelled or archived before its
  disposition is written.
- Money, a deadline, a paid invitation, a client message, a security alert or a needed
  decision always becomes an item in the same run and is named in that run's message
  with its deadline. A deadline before the next scheduled run is sent at once.
- A draft the owner sends that expects an answer keeps an item open as waiting on others.
- Every open item carries a deadline or a next_check date.
- The end-of-run check (templates/run_gate.py) now lists what was read and not
  classified, rejects invalid dispositions, and names open items with no date.
- The auditor samples the ignored lines and reads them in full.

To update an existing installation: replace the skill, copy templates/run_gate.py to
tools/run_gate.py, create data/disposition.tsv with the header line from
templates/setup.md, and add the paragraphs "Everything is tied to something" (section 1)
and "Dispositions" (section 3) from templates/setup.md to your MANUAL.md.

## 1.1 (2026-11-11)

### Why this release exists

In the first weeks of real use by its author, three things went wrong. All three had
the same root: rules were kept as text in more than one place, and nothing checked
that a run had followed them.

- The owner decided a rule: never skip a channel to save time or usage. It was logged
  as a decision but never written into the manual or the run instructions. Over three
  days, four runs in a row skipped the spam folder, the chat list, the group moderation
  queues and a partner portal, and said so only deep inside the log. Once the rule was
  written where the run reads it, the next run read everything and found a real client
  request that had been sitting in spam for two days.
- The manual had a size limit. Because it was over the limit, new rules the owner had
  decided were left out of it.
- The manual and the short run instructions carried the same rules twice, so they
  could drift apart.

### What changed

- One home per rule. Each rule lives in exactly one file. Rules that always apply are
  in `MANUAL.md`. Rules about one person, client, sender or desk are in the new
  `rules_by_subject.md` and are looked up when that subject comes up. Rules for a
  channel stay in `channels.md`, and for a job in its file under `jobs/`.
- A decision that is a rule is not finished until it names the file that carries it.
  The auditor checks this.
- Every scheduled run ends with a small script, `tools/run_gate.py`. It lists every
  enabled channel the run did not read and accepts only a real reason: the tool was
  missing, the page would not load, permission was refused, the channel was not due
  yet, or it was partly read and the run says what remains. Its output is the first
  thing the owner sees in the run's message. "I chose to keep the run short" is not
  accepted.
- The manual no longer has a size limit that blocks a rule. A rule the owner decides
  is written at once; the auditor reports when the manual grows large.

### What it costs

In the author's installation the periodic run now reads about a quarter more text per
run, because it reads the always-rules in the manual as well as its order of steps.
An interactive session reads less than before.

### What is still open

- The check has been tried on recorded past runs and in tests, but at the time of
  this release it had not yet been through a live scheduled run.
- Marionette depends on the owner's computer being on. Runs missed while it is off
  are caught up later, but nothing reads the channels in the meantime.

### Updating an existing installation

Copy `marionette/templates/run_gate.py` to `tools/run_gate.py` in your Marionette
folder, create an empty `view/run_skips.tsv` and a `rules_by_subject.md`, and ask
Marionette in a session to bring your `MANUAL.md` in line with the 1.1 template. It
will show you the change before it makes it.

## 1.0 (2026-11-11)

First public release.
