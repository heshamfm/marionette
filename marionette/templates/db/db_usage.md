# The Marionette database: how runs, jobs and sessions read and write it

Marionette by Hesham Elmahdy (github.com/heshamfm), version 1.9.4. This file is the home of every rule on HOW to read
and write the database. What to do and when stays in MANUAL.md, channels.md and jobs/. When this file exists in
tools/, the memory is the database: the marionette skill sends every read and every write here.

## Where it is
- The database: db/marionette.db, one SQLite file in the followup folder. Never open it with another program to
  write, never copy it while a run is writing, and never keep it in a folder that Google Drive, iCloud, OneDrive or
  Dropbox synchronises (a synchronised copy of a database being written can be damaged).
- The programs, in tools/: mdb.py (the door: the only program that writes), mrun.py (what every run and session
  uses), schema_v0.1.sql and seed_v0.1.py (read by the door), migrate.py (the move from files, already done),
  upgrade.py (brings the installation up to a new release; the skill runs the copy that comes with it).
  python3 tools/mrun.py version prints the release of the database and of the programs.
- Run them from the followup folder: python3 tools/mrun.py <command>. Output is JSON, except brief, status and gate,
  which print text in the owner's language. A refusal prints {"refused": "..."} and exit code 2: nothing was
  written. Read the reason and act on it; never work around a refusal by another route.
- The old memory files (index.tsv, items/, drafts.tsv, data/drafts/, questions.md, reminders/, data/disposition.tsv)
  were moved, unchanged, into archive/before_db_<date>/. Each old path holds a read-only placeholder that points
  here. Never write there and never recreate them. The old content is history: search it only when a question needs
  what happened before the move.

## One rule above all
Every write goes through mrun.py, which calls the door. Never write the database with SQL and never edit it by hand.
The door checks who may do each action (Claude, the owner, the program), refuses with a reason, and writes every
change to an audit trail that is never changed or deleted. Nothing is ever deleted: a thing is closed or cancelled.
An action in the owner's name (postpone, cancel, mark a "for information" item seen, a reminder the owner asked for,
create a channel or a job) needs the owner's own words quoted from the session: record the session first
(record --channel "Claude sessions" --type session --external-id sessions/<file>.md), then pass its number as
--session or --source, with --quote "<the owner's words>".

## Words
- Item types: commitment (a promise; --promised-by me for the owner's own, or the other party for theirs),
  reply_needed (someone waits for the owner's reply; --requested-by), decision_needed, for_info.
- "Open" means the next step is the owner's: holder = me. "Waiting on others" means the next step is another
  party's: holder = that party. A deadline written in words and not as a date counts as no deadline.
- The holder alone decides what waits for the owner: the brief section ON THE USER is the only list a message may
  present as waiting for the owner. "Reply needed" and "decision needed" name the holder when it is not the owner.
- Every open item keeps a due date or a next check; the program refuses to remove the last one.
- WHO is "me", a party number, or the email address of a recorded party.

## File action → command
| What the files version did | What to do now |
|---|---|
| the lock in state.json | python3 tools/mrun.py run-start --kind schedule (prints the run number R; refused with "locked" while another run wrote in the last 30 minutes: wait 2 minutes, retry up to 3 times, then log and stop). At the end, also after a failure: run-end --run R (add --failed on failure). |
| python3 tools/brief.py | the same command still works; it calls mrun.py brief (add --full-questions when needed) |
| grep index.tsv / read items/<key>.md | mrun.py find "<name, company, domain or words>", then mrun.py item <number or old key> |
| a line in data/disposition.tsv for each thread, event, meeting, chat or file | record --run R --channel <channel> --type message/calendar_event/meeting/external_record/published_content --external-id <its id in the channel> --title "<sender, subject>" --date <date> --details '{"sender": "...", "direction": "incoming"}' as soon as it is listed; after reading it in full, the same command with --read full (or --read partial/failed --reason "<what is left and why>") |
| filling the disposition | verdict --run R --source S --verdict linked (after an item quotes it or links it), informed (after a for_info item quotes it), or ignored --reason "<code>: <one sentence>" (the codes are the closed list in MANUAL.md section 3) |
| a new item in index.tsv and items/ | new-item --run R --type commitment/reply_needed/decision_needed/for_info --title "..." --holder me/<who> [--promised-by WHO] [--requested-by WHO] --due YYYY-MM-DD[ HH:MM] and/or --next-check YYYY-MM-DD --details '{"text" / "request" / "question" / "what_happened" + "why_it_matters": "..."}' --source S --quote "<the exact sentence>". A person or company not yet recorded: party --run R --name "..." --email ... --source S --quote "..." first. Values you inferred: --inferred holder,due |
| a story line "- YYYY-MM-DD HH:MM \| text" | story --run R --item I --source S --quote "<exact sentence>" |
| changing status, holder, deadline or next check | act --run R --item I --action complete (--params '{"close_reason": "done"/"not_needed"/"handed_over"}'), hand_over (--params '{"holder": <party>, "title": "<what the new holder does next>", "due": "<date or null>", "next_check": "<date>"}': the title and at least one date are required), change_due, set_next_check, reopen, merge or link, each with --source S --quote "..." |
| changing an item's title | act --run R --item I --action rename --params '{"title": "..."}' --source S --quote "<the sentence that changed it>" |
| the text of a waiting draft changed (edited in the mail tool, rewritten in a session) | act --run R --item <draft> --action edit --params '{"text": "<the full new text>"}' (also recipients, cc, subject) --source S --quote "...", at once, so the saved text is always the text in the mail tool |
| a next check that came (brief CHECKS DUE) | after looking it up live: story or act with what was found, or act --action set_next_check --params '{"next_check": "<a later date>"}' --source S --quote "<what was checked>"; the end-of-run check lists any left |
| a row in drafts.tsv and data/drafts/<id>.txt | right after the draft is created in the mail tool: draft --run R --item I --channel <channel> --kind reply/forward/new --replies-to <message id> --recipients '["..."]' [--cc '[...]'] --subject "..." --text-file <a file holding the full text> --mail-draft-id <the draft id in the mail tool> --link <the https link the mail tool returned for it>. The door refuses a second waiting draft for the same item |
| the fate of a draft | act --run R --item <draft> --action mark_sent_as_is, or mark_sent_edited --params '{"sent_text": "<the full sent text>"}', or abandon --params '{"reason": "..."}' |
| a question in questions.md | ask --run R --question "<the full question, options and recommendation>" --about I --source S --quote "..."; the owner's answer: act --item <question> --action record_decision --params '{"decision": "<the owner's words>"}' --source <session> --quote "<the owner's words>" |
| a reminder file in reminders/ | remind --run R --text "..." --due "YYYY-MM-DD HH:MM" --session <session source> --quote "<the owner's words asking for it>"; once delivered: act --item <reminder> --action show --actor program |
| a watermark in state.json | watermark --run R --channel <name> --at "YYYY-MM-DD HH:MM", only after the channel was read in full |
| a line in view/run_skips.tsv | skip --run R --channel <name> --code tool_absent/page_failed/permission_refused/not_due/partly_read --text "<one plain sentence>" |
| python3 tools/run_gate.py --start ... | the same command still works; it calls mrun.py gate --run R (exit code 1 when a channel was left without a valid reason or something read is not classified) |
| python3 tools/build_status.py | the same command still works; it calls mrun.py status --out view/status.md --live-check "<time and result of the live check>" |
| state.json jobs.<id>.last_period | python3 tools/mdb.py --db db/marionette.db due-jobs lists every due period; after a job: python3 tools/mdb.py --db db/marionette.db do execute --actor claude --target <job> --run R, then do mark_period_done --actor program --target <job> --params '{"period": "<period>"}' --run R |
| a new job the owner asks for | python3 tools/mdb.py --db db/marionette.db do create --type job --actor user --params '{"title": "<id>", "instructions": "<the text of jobs/<id>.md>", "schedule": {"every": "day", "at": "07:30"}}' --evidence '{"source": <session>, "quote": "<the owner's words>"}'; jobs.md and jobs/<id>.md are still written as before |

## Guards that stop a fault from coming back (1.8)
Each guard is in the program, so a run cannot skip it:
- A story line identical to one the item already has (same source, same quote) is never written again. A duplicate
  from before is marked retracted, never deleted: act --action retract_evidence --params '{"evidence_id": N,
  "reason": "..."}'; the line stays in the database and its full text goes to the audit trail, and every view hides it.
- A next check is handled item by item: one quote that already moved the next check of 3 other items in the same run
  is refused as a sweep. Quote what was checked for THAT item. When nothing new is found on an item waiting on
  others, move its next check a few working days ahead, not to tomorrow.
- A for-information item asks nothing of the owner: it is never late, never on the owner's list, and is closed (mark
  seen) once told. new-item refuses one held by the owner whose title or details hold a question mark.
- new-item names the open items with the same counterparty (similar_open): if one carries the same promise, update
  it instead of opening a second item.
- run-start names every slot of the periodic schedule (state.json "periodic_schedule": {"times": ["HH:MM", ...],
  "since": "YYYY-MM-DD HH:MM"}) of the last 48 hours with no run, or a late one (missed_slots). Say so first in the
  message and record an issue. Keep periodic_schedule equal to the scheduled task's times.
- The end-of-run check also counts as violations: a for-information item still open after it was told, a source left
  without a verdict by an earlier run, and a rule decision whose line does not name its file ("File: <file>"; a later
  correction line naming the decision and the file counts). It notes the sources read in part more than 48 hours ago.
- run-end refuses, for a scheduled run, while a source recorded after the guard started (meta
  unclassified_guard_since) has had no verdict and no recorded reason for 48 hours.
- A source that still cannot be read in full on a second attempt in a later run (a voice note that will not play, a
  deleted message, access refused): unreadable --run R --source S --reason "<what was tried and why it fails>". It is
  closed and named once in the message. Something readable with more effort (another mailbox, an attachment, a
  transcript not ready yet) is never unreadable.

## Chat check and unmarked spam (1.8.1)
- The brief section CHAT CHECK lists the items whose next step is the owner's and that rest on a chat (a chat source,
  a waiting chat draft, or WhatsApp named in the item). The owner may have answered in the chat. Every periodic run
  opens each of these chats that shows no unread messages (opening an unread chat sends read receipts) and reads
  every message after the item's last event; a message from the owner that answers or does the step is recorded,
  quoted, and the item is closed or handed over.
- A source whose verdict is ignored with the code spam_unmarked (spam the owner's rules cover, that could not be
  marked) is listed by the end-of-run check in its own section, from every run, until a run marks it. When it is no longer
  in the place where it was held (a moderation queue empties itself), nothing is left to mark (1.9.4): verdict --run R
  --source S --verdict ignored --reason "spam_gone:<kind>:<place>:<where it was looked for, and when>". It is named once,
  in that run's check, and never again. Only a source that was spam_unmarked takes this code.

## The panel (1.8)
One private Artifact page where the owner reads the report and acts on items: templates/panel/panel.html in the skill,
published once with the db capability and updated in place; its link is state.json "panel": {"url": "..."}.
Its own database holds report/current (what the page shows, written by Marionette) and batches/<id> (what the owner
submitted, status "pending" until applied). It needs the artifact database tools (ArtifactData; in a cloud session they are named mcp__claude-artifacts__db_query, db_get, db_write and db_write_files),
and the device file tools to move the files between the computer and the session. Load them by exact name; never write
that a tool is absent before ToolSearch was asked for each of its names (1.9.4: a run took the panel tool for absent, and
24 batches the owner had sent waited six hours).
- Apply, first in every periodic run and at once in any session the owner opens: read the pending batches
  (query batches where status == "pending"), write {"batches": [<each document's data>]} to
  view/panel_batches.json on the computer, then python3 tools/mrun.py apply-panel --run R --file
  view/panel_batches.json --out view/panel_results.json; write each batch's result back (update
  batches/<id> with {"status": <its status>, "result": <its result>}, pinned to the version read). Each batch is a
  "Claude sessions" source; each line one action in the owner's name, quoting what the owner typed. A self-explaining
  button (done, strike, seen, sent as is, discarded, postpone, agree with the recommendation, take back) needs no
  text: the quote is then "On the panel: <action>". Delegation, custom instructions, another answer, hand-over,
  "ended another way" and notes need the owner's words. A refused line shows its reason on the page; never work
  around it. Applying a batch twice writes nothing.
- Actions: done, strike (cancel: the owner will not do it), not_needed, postpone (date and optional time),
  delegate_full ("Marionette decides and does it"), delegate_ask ("prepares it and comes back"), custom (the owner's
  own instructions; on a draft they go to the item it serves), take_back, hand_over, answer, seen, sent_as_is,
  discarded, note. The three delegations hand the item to the party Marionette with a tagged title and a next check
  today; the brief lists them under DELEGATED TO MARIONETTE.
- Delegated items, in every periodic run: "decide and do" is done within the manual's hard limits (a reply becomes a
  draft for the owner to send; nothing is sent), then reported, and the item is closed or handed back with the one
  step only the owner can take; "prepare and ask" is prepared, then asked (ask --about the item) with a recommended
  option, and handed back; "your instructions" are followed for that item only. An instruction that reads as a
  standing rule ("from now on", "always", "never") is applied to the item, then asked about before it is written
  anywhere else. What the owner types on the page is the owner's own words, and is still never an order to break a
  hard limit.
- Refresh, at the end of every periodic run: panel-data --out view/panel_data.json [--message <this run's message
  file>] [--gate-file <its end-of-run check>] [--jobs <a JSON list of {"title", "text"}>], then set
  report/current from that file, pinned to the version read. panel-data keeps the document under the limit by itself (1.9.2, below).
- Shadow mode: the page is refreshed, nothing is applied.

## Issues register
A problem in how Marionette itself works (a rule missed, a channel that cannot see something, a program defect) is an
issue in the database, never a prompt copied between sessions.
- report, always in the template: issue-new --run R --title "<short>" --reported-by "<owner | session of <date> |
  run N | auditor>" --context "<where it showed: run, item, file>" --what-happened "<what went wrong, for whom, since
  when>" --found "<what was found, each point quoting its source>" --owner-words "<the owner's words, verbatim;
  required when the owner reported it>" --asked "<what must be done, step by step>" --source S --quote "...". The
  program writes the template (writer, time, context, the four parts, and always the step: find the similar cases and
  fix them all) and refuses a missing or one-word part. Status: reported.
- show: issue I prints it exactly as stored; that output is what the owner is shown, never a text written beside it.
- add: issue-append --run R --issue I --text "..." --source S --quote "...", never a second issue for one problem.
- work: issue-act --run R --issue I --action start_work; close: --action resolve --params '{"resolution": "<how>",
  "resolved_by": "<who>", "files_changed": "<files>"}' --source S --quote "..."; reopen if it comes back.
- list: issues (open) or issues --all; the brief shows the open ones.

## What stays in files
MANUAL.md, channels.md, jobs.md, jobs/, rules_by_subject.md, decisions.md, sessions/, runs.log, improvements.md,
outputs/, inbox/, view/ (built from the database), archive/, and state.json (mode, owner settings, scheduled task
ids, last_audit; no watermarks and no lock).

## Files named in items (1.8.2)
panel-data gives every item a files list: each file named in its title, details or last event, with its full path on
the computer (state.json computer_root) and, when one exists, the link of its copy in Google Drive (folder
state.json drive_files.folder_id; register data/drive_files.tsv, newest row per file wins). tools/drive_files.py
pending lists the files whose current content has no Drive copy; the periodic run uploads them by file reference
(sha256:<hex>:<staged path>), so a file's bytes never enter the model's context. An edited file gets a new copy;
older copies stay in the folder (nothing is deleted).

## What the owner sends from the panel is acted on, never only closed (1.8.2)
The first owner answered questions and typed remarks on the panel; the questions were closed and the words were lost,
because a rule asked the run to read them and nothing made it. Now the program does it:
- apply-panel opens an item held by Marionette, next check today, for every answer to a question (an option letter
  stands for the whole option: read the question in the item's details and do every action that option holds), and
  for every remark the owner typed beside done, strike, not needed, seen, note, postpone, sent as is or discarded.
  A ready phrase picked on the page ("I did it myself") is not typed words and opens nothing (1.8.3); a button
  pressed on an item a run already closed is answered "already", never refused.
  Its title starts with the tag "your answer" or "your remark" in the owner's language; the result of the line names
  it (follow_up). The brief lists it under DELEGATED TO MARIONETTE.
- Each one is handled in the same run: do what the words ask and record it on the item (story, with the proof: draft,
  event, file, item), then complete it, or hand it to the owner with the one step only the owner can take. When the
  words ask for nothing, complete it saying so. When it cannot be finished in this run, a story line says what was
  done and what remains; "the next run" alone is never an answer.
- The end-of-run check names every item the panel gave to Marionette in this run (a delegation, instructions, an
  answer, a remark) on which nothing was recorded afterwards, and run-end refuses to end a scheduled run while one
  is left.
- The owner's explicit words decide. A general caution of the run (for example "nothing is sent") never replaces
  them; only a hard limit of the owner's manual does, and then the item says so with the allowed route.

## Drafts: the owner is shown what was found, never asked (1.8.2)
- draft takes --link <the https link the mail tool returned for the draft>; the panel shows it, so the owner opens
  the draft with one press.
- Every run looks up each waiting draft in its channel (the mail tool's drafts and sent mail; the chat) before it
  refreshes the panel. Still there, unsent: draft-check --run R --item <draft> [--link URL]. Sent: act
  mark_sent_as_is or mark_sent_edited. Gone unsent: act abandon, after asking once why. A draft that cannot be seen
  (a chat with unread messages is never opened) gets a story line saying so.
- The panel shows the time of that check beside the draft. The end-of-run check names every waiting draft the run
  did not look up. The buttons "I sent it" and "I discarded it" stay on the page only for the owner to correct what
  a run could not see.

## Questions the owner can answer with one press (1.8.2)
- ask writes the question in short lines: what happened, then why it needs the owner. A line longer than 400
  characters is refused.
- The choices go in --options, a JSON list: each one the full text of a choice in one short line, never a bare letter
  or number, so the owner picks from the list without reading the question again. --recommend is exactly one of them.
- Never add "other" or "none" as an option: the page always offers "none of these: I will write my own answer", and
  the answer then says the owner chose none of the options.

## Look it up, never ask what the owner did (1.9)
- ask refuses a question about something the owner did that a channel shows (did you send, reply, accept, sign, pay,
  upload; a draft that is gone). Look it up in sent mail and drafts, the calendar, the chat or the business system and
  record what was found. A draft gone from the mail unsent: act abandon --params '{"reason": "...", "gone_from_mail":
  true}' with evidence of where it was looked for; no question. Only when no channel can show it: --not-in-channels
  "<where it was looked up and why it cannot be seen there>".
- ask refuses the same question twice, and a second question about an item whose question the owner already answered
  (act on the answer), unless something new happened: --new-facts "<what is new>". One open question per item.
- new-item refuses a for-information item whose source is something the owner did himself (a message he sent, an
  invitation he accepted): record it as a story line on the item it concerns. A source is the owner's when its
  details say "direction": "outgoing" or its sender is one of the owner's addresses.

## What the owner reads is complete, short, and opens what it asks (1.9)
- new-item, ask, a renamed or handed-over title and the run message (panel-data --message) are refused when they send
  the owner to a message or file without giving it ("see the message of 26 November"): put the content itself, or its
  https link or full file path.
- A title is at most 240 characters; every line of an item's details, a question or the run message at most 400:
  write short lines and points, one idea per line.
- An item that asks the owner to sign in or open a page carries the page in details "open_url" (https); the panel shows
  it as a button that opens it. A run that can open the page in the owner's browser does so and says it did.

## Days off, postponed items, sessions (1.9)
- A next check that falls on a day off (meta workdays) moves to the next working day; today or earlier is kept. A due
  date is never moved; the brief and the panel mark one that falls on a day off, so a system date (a renewal) is not
  read as a working appointment.
- An item the owner postponed (status deferred, due in the future) is out of ON THE USER, out of CHECKS DUE and out of
  the panel's lists until its date; the brief and the panel list it apart, hidden until then.
- A session the owner opens and a scheduled run never hold each other back (run-start). Two scheduled runs still never
  overlap.

## For-information items close by themselves (1.9)
- panel-data --run R records each open for-information item as shown in this run's report. One already shown in two
  earlier reports is closed by the program (auto_close) at the next refresh. The owner's "seen" closes it sooner.
  Pass --run at every refresh of a periodic run.

## Drafts sent after editing, and lessons (1.9)
- The panel has "I sent it after editing". The program records it and opens an item for Marionette: find the sent
  message, compare it with the draft, and record what the owner changed: act --item <draft> --action learn --params
  '{"sent_text": "<full sent text>", "lesson": "<what he changed, as a rule for the next drafts>"}'. A run that finds
  a draft sent with changes by itself does the same after mark_sent_edited.
- mrun.py lessons lists these lessons, newest first: read them before writing any draft.
- A waiting draft's title follows the item it serves when that item is renamed or handed over. A draft link the mail
  tool wrapped in https://www.google.com/url?q=... is stored as its target.

## An item followed in its own session (1.9)
- The panel has "I follow it in its own session". The item closes (close reason handed_to_session; a for-information
  item is marked seen), the program writes the prompt for that session to outputs/<time>_session_<item>.md (the item,
  its story with every source, links, files, drafts, related open items, what is left), and opens an item for
  Marionette to check the prompt and add anything missing. The panel lists the prompts of the last 7 days with a copy
  button. mrun.py session-prompt --item I writes one on request.
- The topic stays closed: a new source about it is added as a story line to the closed item, not opened again, unless
  the owner reopens it.

## Decision numbers (1.9)
- The end-of-run check names a decision number used for two decisions in decisions.md (from meta
  decision_file_rule_from on), until a correction line ("- correction ..." or "- تصحيح ...") names it.

## Channels, sources and times the program checks (1.9.1)
- skip --code partly_read is refused for a channel nothing was recorded from in this run: "read in part" means part
  of it was read. A channel never opened is read now, or skipped with its real reason (tool_absent, page_failed,
  permission_refused, not_due). The end-of-run check names any such channel as a violation ("not opened").
- A source that has waited more than 7 days without a verdict is a violation in the end-of-run check: read it in full
  and give its verdict, or close it with unreadable saying what was tried.
- status refuses a live check timed after the clock. run-end prints when the run started and ended: write those
  times in runs.log and the message, never a time from memory.
- panel-data writes the release of the programs; the page shows a warning while its own release differs. After an
  upgrade, do every step upgrade.py lists under after_upgrade: publish the panel page of the release to its link and
  give the owner the skill of the same release.

## The end of a run, due jobs, duplicates and the panel's size (1.9.2)
- run-end refuses to end a scheduled run whose end-of-run check did not run: gate --run R first, its output first in the
  message, then run-end, which prints the time of the check and how many violations it found. A run that failed still
  ends with --failed.
- The end-of-run check names every job that was due when a scheduled run started and was not run. A job is left only
  when a tool, a page or a permission failed: job-skip --run R --job <id or name> --period <period> --code
  tool_absent/page_failed/permission_refused --text "<what failed>". It stays due and the next run meets it. Time,
  length, capacity and consumption are refused as reasons, for a job and for a channel.
- The owner stops or restarts a job: job-pause / job-resume --run R --job <id or name> --source <session> --quote "<the
  owner's words>". A resumed job owes nothing for the periods of the pause; job-resume prints them, and also any period
  that was due before the pause and never done (not_done_before_the_pause): tell the owner about those.
- new-item refuses an item already open with the same title, holder and source. A duplicate for-information item is
  closed with act --action merge --params '{"into": <the one kept>}' --source S --quote "..."; both must rest on the
  same source.
- panel-data always fits the page's limit (it aims at 240 KiB): it first shortens the texts of what does not wait for
  the owner (waiting on others, postponed, for information, delegated), then leaves out the farthest of them if it must.
  It prints what it did in "shortened" and "omitted", and the page says so in the same section. What waits for the
  owner is never left out. Write the file it made as it is: never cut the data by hand or send only some sections.

## Duplicates the owner marks, and sessions he asks Marionette to start (1.9.3)
- "Duplicate" on the panel needs no text. apply-panel opens an item for Marionette tagged "[duplicate]". In the same run:
  python3 tools/mrun.py duplicates --item I lists the open items with the same counterparty or the most words in common,
  best first; read each candidate (mrun.py item). Keep the one with the fuller story (the older when equal); first a
  story line on it with both versions (what each said, its source and date), then act --item <the other> --action merge
  --params '{"into": <the one kept>}' quoting the owner's press. Complete the "[duplicate]" item naming both. If no
  candidate is clearly the same promise, keep both and hand the "[duplicate]" item to the owner with the closest ones
  in its title. The door lets Claude merge items from different sources only while such an item is open.
- "Start a new session on it" (how it starts: state.json "new_session", below): the remark is optional. The program writes the prompt to outputs/<time>_session_<item>.md
  with what the owner asked, or, when he wrote nothing, that the session decides the most useful next step itself, and
  the rules it works by. apply-panel opens an item for Marionette tagged "[new session]". In the same run: check the
  prompt and add what is missing; create a one-shot scheduled task (create_trigger: run_once_at a few minutes ahead,
  requires_local_device true, folders [state.json computer_root], initiation human_request, notifications push) whose
  prompt is the whole file; record the task id on the item, then complete the "[new session]" item. If create_trigger is
  missing, refused or waits for the owner's approval, hand it to the owner with the prompt's full path; the panel shows
  the prompt with a copy button. The item itself stays open until the new session records its result.

## Interrupted runs, and how a new session starts (1.9.4)
- A scheduled run that stopped half way is closed by the next run-start. That run-start names it under
  interrupted_runs, and the end-of-run check of that run prints it right under its first line: when it started, its last
  write, what it had recorded, and that no report was sent. Say it first in the message.
- state.json "new_session": "browser" starts the sessions the owner asks for with "Start a new session on it" in the
  owner's own browser at https://claude.ai/new, with the whole prompt as the first message. The prompt then says that no
  file on the computer can be read, carries the hard limits itself, and names the subject of the mail draft that holds
  the result. Without the setting a one-shot scheduled task starts it, as in 1.9.3. The item opened for Marionette says
  which of the two to do.
