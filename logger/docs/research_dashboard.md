# Private research dashboard

The researcher entry point is **http://solar.usilu.net:7001/dashboard** on the
existing USI network/VPN. It has a shared password and switchable English/Italian
UI. It uses Flask/Jinja, with its own templates, styles, server-side authentication,
CSRF tokens and storage. Student session resets and browser storage do not grant
or reuse research access. The research pages never load the student logger.

The header keeps the gold search mark and utility controls on the top row: **Guide**,
**Study settings**, the language switch, a separator, then **Log out**, which always asks
"Do you really want to log out?" in a Yes/No pop-up first (and names any unsaved work it
would discard; Esc answers No). The mark links back to **Sessions**. The second row
centers the two main sections, **Sessions** and **Data and history**. Pale-gold
highlights follow the selected section and grade, with text labels for status. Warnings
use their own orange-red colour and a triangle icon so they stand out from the yellow
interface.

## Student fullscreen entry

Open the student site at `/` or `/welcome`, then tap **Inizia**. On a browser
that supports and allows fullscreen, this existing button enters fullscreen and
opens the ID page. Keyboard users can focus the link and press Enter. There is
no installation step and no additional fullscreen button. Browsers require this
interaction: opening the URL alone cannot force fullscreen.

The welcome document then hosts the student app in a same-origin frame, keeping
fullscreen active while the child moves between questions, answers, results and
the viewer. The student routes retain their existing logger and Back protection.
The address bar keeps the outer welcome URL; the active student route is inside
the frame. Research dashboard pages must still be opened separately.

If fullscreen is unavailable, disabled or refused, **Inizia** opens the usual ID
page in the browser. This includes older browsers that only offer a prefixed
fullscreen API. Leaving fullscreen with Escape or the browser's own control
keeps the app usable. Every student page now retries fullscreen on each tap,
click or key press when it is not already active, including answers, search,
the viewer controls and the final recap. Inside the persistent host, the request
targets the outer document so navigation continues in fullscreen. Escape itself
does not trigger re-entry. A refusal never blocks the control's normal action,
and the next interaction can retry. Directly opened student pages also retry,
so returning to **Inizia** is unnecessary. Interactions inside an external
website's embedded frame cannot be observed by the app; use the viewer's own
controls to re-enter fullscreen.
Reloading the top-level page exits fullscreen and follows the existing server-side
session recovery; the next interaction on the recovered page retries fullscreen.
Fullscreen does not lock the device to this app. Check the actual classroom
tablet/browser before the session, including keyboard, rotation, result previews,
Back gestures and exiting fullscreen. Chromium tests do not replace an iPad/Safari
or Android hardware acceptance check.

## Sessions, live view, statistics and guide

**Sessions** is where the dashboard opens. **View and manage** lists the sessions of a
school year, optionally one class, grouped by status:

| Group | Meaning |
| --- | --- |
| **Today** | The date is today and at least one child can start. Has a **Live** button. |
| **Published** | Confirmed and ready: a future date, IDs and approved questions for every child. |
| **Drafts** | Children cannot start yet. Each draft says what it needs, linking to that step. |
| **Past sessions** | The date has passed. Collapsed. |
| **Removed sessions** | Removed from the schedule, with **Restore session**. Collapsed. |

The status is worked out on each request and is never set by hand. Approving the questions
is usually the step that makes a session Published; the session itself never shows "Approved".
Numbered slots nobody has filled in are not listed, and **Create** fills the lowest free one
for that class. The list opens on the later of the saved current year and the year of today's
date, and a session dated today stays listed whichever year is selected.

**Create** asks for an optional name and the date, then the class, and opens the session's three
steps. **Open** on a row shows the same steps, with **Remove session** at the bottom.

The **live view** of today's session shows class totals, one row per child and the class
question by question. It checks for changes every 5 seconds while its tab is visible, and rows
update in place, so an open child and keyboard focus stay put. Opening a child shows the figures
of each finished question; a question in progress only says since when. Logs reach the server
when a child changes page and at least once a minute, so a child with no recent update may still
be working. A visible live page keeps the researcher signed in; the 8-hour limit still applies.
It says when it is reconnecting and when the researcher has been signed out.

Each unfinished child's row also says where the tablet is now. **Fuori dalla pagina** (Off the
page): the app has been hidden for more than a moment, because another app, the home screen or a
locked screen is in front. **Nessun segnale da N s** (No signal for N s): the tablet has sent
nothing for 30 seconds or more, so it is off, out of the network or stuck. Every child page sends a
short signal every 2 seconds (`/presenza`, `static/connection-watch.js`), stored in
`presence.sqlite3` in the research state folder, apart from the logs and the progress database. If
the signal fails, the rows show less and nothing else changes. A tablet that is visible and
signalling adds nothing to its row.

On the tablet, when the server has not answered for 10 seconds or the tablet goes offline, a full-screen notice
says "Il collegamento non funziona. Alza la mano e chiama un adulto." and closes by itself when the
server answers again. When a page cannot be loaded at all, a small service worker (`static/sw.js`)
shows the same message instead of the browser's error. It handles only the children's GET page
loads, never answers, logs or the dashboard. To retire it, serve a `sw.js` that unregisters itself.
The log records `pageHidden`, `pageVisible`, `connectionLost` and `connectionBack`.

### Classroom map

**Map** next to **List** shows the class in its classroom, drawn to scale: the desks, the board, the teacher's
desk, doors and windows, and one circle per tablet, on its desk, with the ID written on its sticker. The list opens
first until the session has a room; afterwards the map, unless this browser last chose the list. In the map one
slim bar holds **Map / List**, the room, whether monitoring is live, **Sound alerts** and a link to the Rooms page;
the four counters become one line, the tablets that need an adult sit in a banner above the room, and a tablet's
details open beside it.

**Rooms page.** Morning and afternoon happen in different classrooms, so each classroom is drawn once on
**Rooms** (in the menu, between Sessions and Data and history) and reused. Type the room's width and depth in
metres; the floor shows 50 cm squares with a darker line every metre. Add pieces from the left, by a click (in
the middle) or by dragging them onto the room: a **double desk** (130 × 50 cm), an **island of 2 or 4 desks** pushed
together face to face, which moves and turns as one, the **teacher's desk**, the **board**, a **door** (its swing
follows its rotation) and a **window**. Drag a piece to move it: it moves by 10 cm and lines up with other pieces
nearby (a blue line shows it), Alt moves it freely. The round handle turns it 15° at a time, Shift for any angle;
the panel on the right takes an exact angle. Each desk has one tablet spot, because two children share a tablet;
**Tablets on each desk: 2** adds a second spot for when every child has a device. Keyboard: arrows move by 10 cm
(Shift: 50 cm), R / Shift+R turn by 15°, Ctrl/⌘ D duplicates, Delete removes, Ctrl/⌘ Z and Shift+Z undo and redo.
Nothing is sent until **Save the room**; if someone else saved that room meanwhile, the save is refused and their
version is shown. **Duplicate this room** starts a new room from a copy; **Delete this room** removes it from the
list (sessions keep their copy). Rooms never keep IDs, so another class never comes along.

**A session's room.** In the map, choose the room: the session gets its own copy. The live view never changes the
room's shape. If the room is edited later on the Rooms page, the map says **The room ... was changed** until
someone presses **Use the new version**; the IDs whose desk still exists stay where they were, the others go back
to **Not placed**.

**Placing IDs.** Tap an empty spot **+** on a desk and choose the ID among those not placed yet, or drag an ID from
**Not placed**, under the room, onto a spot. A tap on a tablet only opens its details: to move it, use **Move** in
the details and tap the new spot (Esc cancels); **Take off the desk** puts it back among **Not placed**. Each
placement is saved at once and changes only that ID, so two researchers placing IDs at the same time do not undo
each other; a spot someone else took meanwhile is refused and the map catches up. An ID in **Not placed** is still
monitored and can still start: placing is a display choice, never an admission or attendance rule.

**Colours.** Each circle keeps its large ID, upright whatever the desk's angle, and adds a thick ring and an icon
(✓, !, ✕, ?); its desk turns amber or red too, and the banner and the details say the reason in words, so colour is
never alone. Amber and red pulse gently (steadily with reduced motion) until the problem actually recovers.

| Colour | Means |
| --- | --- |
| Grey | Not connected yet: no tablet has chosen this ID since the last reset. Not a failure. |
| Green | Recent contact and no known problem. Not a promise that the next search or save will work. |
| Amber | **Signal late** (4 s), **SOL page not visible**, **Silent while hidden**, **Out of full screen** (only where the browser has full screen), **Search not back** (20 s), **Two tablets, one ID** |
| Red | **No contact** (6 s), **Search unavailable** (the engine refused; a search with no results is fine), **Save not confirmed** (the server refused or could not store an answer, or the tablet got no confirmation after its own retries) |

Above the map, **N tablets need attention** lists every amber and red tablet, the worst first, with how long the
problem has lasted; a click opens its details. The list shows the same state next to each ID. A click on a circle
opens its details: its desk in the room (for example **Island 1 · desk 2**), the current problems with how long
they have lasted, the last contact, where the tablet is (ID chosen before the practice,
practice, experiment, recap, finished), the SOL page, full screen, the last confirmed save, the list's progress
(nothing before a run exists), and the last ten problems with when they began and recovered.

**Timing.** Tablets report every 2 seconds and the map asks every 2 seconds, so a tablet that stops is amber
about 4–6 seconds after its last signal and red after about 6–8. These are targets, not guarantees, and the
child's own "chiama un adulto" notice can come first. The constants are `BEAT_SECONDS`, `LATE_AFTER`,
`LOST_AFTER` and `SEARCH_STALLED_AFTER` in `research_dashboard/monitor.py`, with `BEAT_MS` and
`NOTICE_AFTER_MS` in `static/connection-watch.js`; tune them after the classroom trial and record the outcome here.

**What it cannot know.** A hidden page means another tab or app, the home screen or a locked screen: which one
cannot be known, and a hidden page may stop sending, so silence after hiding is amber, not red. Silence alone
cannot tell Wi-Fi from VPN from a closed browser or a stopped server: hence **No contact — check the tablet, the
Wi-Fi and the VPN**. A disconnected tablet's details arrive only after it reconnects. If the map's own feed fails,
or the researcher is signed out, the whole map fades and says it is not current; no tablet is blamed and nothing
beeps.

**Sound.** **Sound alerts** is off by default. Once switched on, a short beep marks each new problem, at most one
every 4 seconds; problems already present when the page opened, and repeated polls, never beep. Tablets never
make this sound.

**Lifecycle and storage.** A tablet is registered when an adult chooses a valid ID, before the practice, and
stays registered through the practice, the run and the last page (it has its own cookie, `sol_monitor`, which
Salva does not clear). `/welcome?reset=1`, the logo's long press or a new ID chosen on the same tablet retires
it; a registration also ends after 16 hours. Test IDs are not registered. Everything lives apart from the study:
`research-state/monitor.sqlite3` (registrations, latest report, incidents, the last 400 history entries per
session, none older than 30 days) and `research-state/rooms.sqlite3` (rooms, and each session's copy with its
IDs' spots). No answer text, query, screenshot or app name is ever stored, and no log, attempt,
export or count reads these files. A monitoring failure never fails a page, a save or an admission.

**Before relying on it in class**, check on the real tablets in Brave over the VPN: 10 tablets prepared at once
with simultaneous searches and saves; normal and slow page changes; leaving and re-entering full screen,
switching Brave tabs, switching apps and locking the screen; a short network cut, removing the VPN, a stalled
request, and recovery; a refused save followed by the successful retry; the researcher's own network lost and
back; sound off; and the morning-to-afternoon reset with new stickers and another room.

**Task statistics** come from the logged events:

| Figure | How it is worked out |
| --- | --- |
| Time | From the first `TaskStarted` to the first `TaskEnded`. Time away is not subtracted. |
| Logged events | Every event recorded for that question. |
| Searches | `querySubmitted`, with `searchNoResults`, `choseAutoCompleteSuggestion` and `clickedDidYouMeanSuggestion` beside it. |
| Results opened | `clickedResult`, with the average position from `rank`. |
| Time on pages | The sum of `durationMs` in `webpageClosed`. |
| Difficulty signals | `taskQuestionHelpClicked`, `searchError` and `webpageLoadFailed`. |

A count of 0 means none were logged; a dash means there was nothing to measure. A child's page
shows these per question and, with totals and small charts, across sessions. Choosing a session
in **Data and history** shows the class by question, grouped by what was asked because the order
is shuffled per child. In class figures each child counts once per question, using their latest
run that finished it, and "typical" is the median. The figures are not added to exports.

The **guide** at `/dashboard/guide` opens by itself on the first sign-in in a browser, unless
the sign-in was on its way to a specific page, and the **Guide** button brings it back. Sign-ins
are shared, so this is remembered per browser. It has four parts: preparing a session (with the
session's topic word), in class with the tablets (setting a tablet's number, resetting it, the test
IDs), on the day and afterwards, and the settings (with the practice question). After changing a page
the guide shows, run `python tools/capture_guide_screens.py` from `search-app` (needs `requirements.lock`
and `requirements-browser-test.txt`) and commit the pictures. It starts the whole app with a stand-in
search, so it also photographs the tablet pages, which are in Italian in both languages. The pictures
show demo data only. When a topic word or a test ID is added, the guide's topic and test steps must
name it; `tests/test_guide.py` checks.

On the participant list, **Deactivate selected** deactivates several children after one review, in
one transaction. Reactivating is one child at a time with **Edit enrollment**.

## First deployment

1. Follow the [production readiness and recovery guide](production_readiness.md).
   Schedule the first upgrade after all children have finished: it replaces the old
   shared signing key. Back up all collection/state directories before upgrading.
2. Build the image and configure the private credentials below before running
   `scripts/deploy.sh`. The deploy script refuses a dirty server checkout, preserves
   the previous image, takes a verified backup and waits for readiness. Normal Compose
   builds from a clean checkout should supply the revision explicitly:
   `SOL_GIT_COMMIT="$(git rev-parse HEAD)" docker compose build search_app`
   (run from `logger`). The app-version label defaults to `v2`; override
   `SOL_APP_VERSION` at build time for later releases. Unknown revisions stay
   unknown; historical logs never inherit the currently running version.
3. From `logger` on the server, set a password interactively:

   ```bash
   mkdir -p research-secrets
   docker compose build search_app
   python3 search-app/tools/setup_runtime_secret.py research-secrets/student-secret
   docker compose run --rm --no-deps --volume "$PWD/research-secrets:/secrets" search_app python tools/set_research_password.py /secrets/password.hash
   ```

   The helper prompts without echo, stores a salted scrypt hash in a mode-0600
   file, and never prints the password or hash. The normal service mounts this
   directory read-only. Missing, unreadable, plaintext or invalid credential
   configuration disables research access (503), including exports and APIs.
   No credential is committed. Rotating the hash invalidates existing research
   sessions on their next request; no app restart is needed.

   The shared password does not expire. The same command is the only way to change
   it and to reset a forgotten one (decided 2026-11-02). Only sign-in sessions end:
   after 30 minutes without activity or 8 hours, researchers sign in again with the
   same password. Single sign-on (SWITCH edu-ID) or self-service recovery may come
   later.
4. Open `/dashboard`, log in and choose a UI language. In **Sessions**, open a session
   from the list or use **Create**. A session's page shows its name and class, with a
   link back to the list.
   Save its name and date in step 1. **The school year follows from the date**
   (September–August) and is never typed: a date in another school year files the
   session under that year and opens it there. A session with collected data cannot
   change year. If nobody is enrolled in that class for a later year yet, step 2 says
   so and links **Prepare the next school year**. On initial setup, saving also
   confirms the first school year and enrolls the default IDs in one transaction.
   Defaults are exact IDs `1`–`20` for 4th Grade and `21`–`40` for 5th Grade.
   Check and correct the class IDs in step 2. **Import participants from other
   classes** opens a pop-up listing the other children in the study, grouped by
   their class this year (or their last class); ticked children keep their ID and
   move to this class. **Create new participants** opens a pop-up for new IDs and
   flags IDs already in the study while you type. Without JavaScript both lead to
   **Edit participant IDs**. Review the proposed changes before confirming. All active IDs enrolled in that
   class/year are included automatically in every session; no attendance selection
   is required. Inactive children cannot be enrolled through this shortcut.
   **Edit participant IDs** searches for one complete, case-sensitive ID: `1`, `001`
   and `Child-A` remain distinct. When the filters hide a searched ID, the page says
   where it is instead of "no matches": enrolled in another class (with a link to it
   there, where **Edit enrollment** moves it), not enrolled this school year (last
   class shown), hidden by the status filter, or not in the study at all.
   **Clear filters** restores the class list without
   changing the session/year. Filtering never changes student availability. Session
   enrollment forms keep the year fixed; choose another session/year in preparation
   or use the permanent register for other annual changes.
   Dates use Europe/Zurich. Planning another year does not switch the current year.
   Prepare the three V2 sessions per grade with explicit dates; no monthly spacing is required.
   In step 3, enter three topics/questions or explicitly load previous questions
   from the library, edit them, and approve the assignment. Drafts remain visible
   in the preparation page and can be reopened. Saving a draft and returning, or
   approving questions, returns to the same session with the year/class retained.
   Missing session years/dates, missing annual enrollment and incomplete/unapproved
   drafts stay unavailable to students.
   The library remains available without puzzle files. No old per-ID assignment is carried
   into V2 Session 1. Existing extra sessions and their history remain accessible.
   3rd Grade starts without any numbered sessions. Saved historical assignments
   remain active, but their editing controls are currently hidden. **Sessions** retains
   the full session history, up to 100 sessions per grade, and **Study settings** the
   annual promotion and historical links. **Data and history** opens the reporting view.
5. Verify a test run, its question/answer association and a task/participant ZIP
   before classroom collection. **Permanent participants** manages exact IDs, yearly
   enrollment and active/inactive status. The preparation page shows questions and
   readiness together. All IDs use that grade/session
   shared question set unless **Set individual questions** saves an exception for that ID.
   Removing an exception returns that ID to the shared set. A saved incomplete exception
   blocks that participant rather than falling back to shared or legacy questions.
   **Questions by participant** uses the same table in preparation and the question
   editor: ID, question source, configuration and actions. **Personalize** opens
   individual questions; **Edit** appears when that ID already has its own set.
   Students can start only on the configured date in Europe/Zurich; otherwise the app
   displays **Session not available**. Missing an earlier session does not block today.
   Each child must retain the same ID across all study sessions; a tablet number
   may serve as that ID only if the assignment to the child is maintained.

The app must keep the configured data and state directories on the same server.
No importer, external collection service or cross-server synchronization is added.

## Storage and configuration

| Host directory (Compose) | Purpose |
| --- | --- |
| `logger/logs` | Existing archive, mounted read-only at `/app/legacy_logs` |
| `logger/logs-v2` | Fresh V2 log collection, mounted at `/app/logs` |
| `logger/research-state` | Private settings history, immutable attempt snapshots, auth, throttle state and rebuildable index |
| `logger/research-secrets` | Private password hash and stable student signing key; never indexed or exported |
| `logger/student-sessions` | Persistent student cookies’ server-side state and frozen task order/questions |

All five directories should be backed up with access restricted to researchers
and server administrators. Do not publish them through a web server's static root.
An empty V2 directory is intentionally separate from the old collection. **Legacy**
records have their own identities; numeric ID `6` in Legacy is not automatically
the V2 child `6`. Explicitly classified historical records appear alongside the
current collection in the dashboard's grade/session downloads, with separate
source IDs and archive folders. **Link historical records** lets a researcher review
a date-scoped continuity link against the study register. Only confirmed links
combine the child’s historical and V2 records in a study participant view/export.
API exports explicitly selecting
`collection=v2` continue to contain only V2 sources.

| Setting | Default / meaning |
| --- | --- |
| `SOL_LOG_DIR` | `logs_v2` outside Compose; new student log destination |
| `RESEARCH_LEGACY_LOG_DIR` | `logs` outside Compose; earlier read-only collection |
| `RESEARCH_STATE_DIR` | `research_state` outside Compose |
| `RESEARCH_PASSWORD_HASH_FILE` | Private hash file; Compose sets `/app/research-secrets/password.hash` |
| `RESEARCH_PASSWORD_HASH` | Alternative secure server configuration; only used without a hash file |
| `RESEARCH_COOKIE_SECURE` | `0` for the explicitly selected existing HTTP/VPN deployment; set `1` with HTTPS |
| `SESSION_COOKIE_SECURE` | Student cookie HTTPS setting; set `1` with HTTPS |
| `SOL_ENV` | Compose sets `production`; production requires a configured private signing key |
| `SOL_SESSION_DIR` | Persistent filesystem sessions; Compose sets `/app/flask_session` |
| `FLASK_SECRET_KEY_FILE` | Stable private student key; Compose sets `/app/research-secrets/student-secret` |
| `FLASK_SECRET_KEY` | Alternative private environment value; at least 32 characters |
| `SOL_APP_VERSION`, `SOL_GIT_COMMIT` | Build-time version metadata captured for newly started runs |

For direct local Flask use from `search-app`, set `RESEARCH_LEGACY_LOG_DIR=../logs`
to inspect this checkout's existing archive. The `scripts/local-ui.sh` preview
uses separate Docker volumes for V2 logs, Legacy preview logs and research state;
it does not write to the server collection or this checkout's historical logs.
The preview shares the local password-hash mount, so configure a local test password.

### Connection and authentication limits

The user-selected initial URL uses **HTTP on the existing USI VPN/network**.
The dashboard password is access control, not transport encryption. Credentials,
auth cookies and research responses are not encrypted by Flask over HTTP;
protection in transit depends on the actual network/VPN path. This is an explicit
deployment limitation, not a claim of HTTPS security. Keep port 7001 restricted to
the existing private network. For an HTTPS reverse proxy, set both secure-cookie
flags to `1` and restrict direct HTTP access to the backend. No proxy-supplied
client-address headers are trusted by default.

The research cookie is opaque, HttpOnly, SameSite=Lax and scoped to `/dashboard`.
It expires after 30 minutes without a research request or 8 hours absolute. Logout
revokes the server record. Authentication and failed attempts are stored in SQLite,
shared by the two Gunicorn workers, independently from Flask's participant session.
Five failed attempts per source IP in a rolling 15-minute window (and a global cap
of 100 attempts) throttle further password checks. A NAT/proxy can make several
researchers share the same source-IP limit. All research POSTs, including login,
require a session-bound CSRF token. Research responses use `no-store`, escaped
templates, a restrictive CSP, and no CORS. The student app grants no cross-origin
access either: every student page and script is same-origin.

### Student app safeguards

- Search titles/snippets are shown as text; only the engine's emphasis tags
  (`<b>`, `<strong>`, `<i>`, `<em>`, `<br>`) are kept. Queries are always escaped.
- The page viewer opens only `http`/`https` addresses.
- `/iframe_check` (frame-embedding probe) and `/autocomplete` (paid API) work only
  for a participant in an active session. The probe fetches only a result link shown
  in the current task (any other address gets `not-a-search-result`) and re-checks
  every redirect target against private, loopback and reserved addresses.
- Uploads are limited to 16 MiB. Student responses send `nosniff`,
  `X-Frame-Options: SAMEORIGIN` and `Referrer-Policy: same-origin`, so children's
  queries in our URLs are never sent to the pages they open.
- Server log warnings name only the event type and position, never queries or answers;
  the search backend logs neither corrected queries nor autocomplete suggestions.
- Malformed result addresses are refused like any other non-web address.
- On tablets, the search bar moves up when the on-screen keyboard would cover it.
  The typed query and the **Cerca** button stay visible while the student types.
  The bar returns to its original position when the keyboard closes.

### End of the experiment

After **Salva l'attività** and **Chiudi** on the recap, the tablet shows "Complimenti! Siete
arrivati alla fine! … Alzate la mano per dire che avete finito!" and stays there, so the group
knows it has finished. The run is already saved and closed. A tap does nothing; to prepare the
tablet for the next group, a researcher **holds the SOL logo for three seconds** (it fades while
held) and the welcome page opens with a fresh session.

### Recap PDF

When a group presses **Salva l'attività**, the server keeps a PDF of the session, downloadable from
the participant's page; the tablet keeps nothing. Its first page is the recap picture as the tablet
showed it: the theme's drawing, "Domanda N" in the order the group met the questions, the first
answers with their stars and the final answers on their cards, and the arrows. It is drawn on the
server with ReportLab (`recap_picture.py`), at the card positions of `recap.css`, so a change of the
recap's layout needs the same change there (a test compares them). The drawing goes into the PDF as a
JPEG, so a PDF weighs 300–650 KB instead of 3–5 MB of raw pixels. A card holds what fits; the text
pages that follow keep every answer in full, as before. A session without a recap picture (an
unknown theme) keeps the text pages only.

PDFs saved before the picture page existed (22 November 2026), such as those of 10 November, can be
drawn again from the saved answers, with the code Salva uses now:

    docker compose exec search_app python tools/redraw_recap_pdfs.py --date 2026-11-10          # shows, changes nothing
    docker compose exec search_app python tools/redraw_recap_pdfs.py --date 2026-11-10 --write  # backup, then replace

With `--write` it first keeps the old PDFs in `recap-pdfs-before-redraw-<date>-<time>.zip` in the
research state folder (`logger/research-state/` on the server), then replaces them in one transaction,
each only if nobody changed it meanwhile. Test runs, topics without a picture and PDFs that already
have one are left alone, and the time of Salva stays. It prints IDs and topics, never answers.

## Research interpretation

- A **study session** is the configured grade/date classroom experiment. It is
  separate from the technical session UUID, log ID and application run.
- New runs snapshot the explicitly selected session ID, name, date, question theme,
  stable question IDs, wording, metadata and randomized order. Editing the calendar or
  assignment does not change those snapshots or reclassify recorded runs. Older
  sidecars with a session ID keep that ID; records without an ID retain date-based
  historical classification. Crossing midnight does not change the chosen session. Every restart/run is retained;
  repeated runs appear separately and are never merged into one answer set.
- The roster preserves exact strings, including configured prefixes and digit
  padding. `01` and `1` are different. Overlapping generated IDs and duplicate dates
  for the same grade are rejected. Unknown or conflicting identities are visible
  in **All participants** for the current collection or **Historical collection**
  for the archive, never inferred from sanitized filenames.
- Grade and school year captured in new run metadata are preserved if settings
  later change. Historical assignments classify older records using their source
  collection, exact participant ID and date; current roster ranges provide a
  fallback for V2 records without a recorded grade or historical assignment.
  Calendar edits reclassify dates explicitly; prior settings revisions are retained in
  `research.sqlite3`, and exports name the revision used. Settings saves use an
  optimistic revision check to prevent concurrent researchers overwriting each other.
- Starting a V2 run writes an immutable `.run.json` sidecar containing the original
  participant ID, technical IDs, Swiss start date, grade, school year and session mapping then
  known, settings revision, actual app version/commit, and presented task order with
  topic IDs, titles and question text. The snapshot is first committed to
  `research.sqlite3` in the same transaction that rechecks admission. If sidecar
  publication fails, the snapshot remains recoverable; uploads and dashboard refresh
  retry publication. If durable admission fails, START fails visibly and preserves
  any existing student attempt. Historical questions and versions remain unknown
  when the original records do not contain them.
- Student pages upload unsent events while the child works: when a page loads,
  every minute, and when the page is hidden or closed, as well as when a task is
  submitted. An interrupted run (lesson over, iPad switched off) therefore keeps
  everything up to the last page instead of losing the unfinished task. Each batch
  keeps its identifier until acknowledged, so retries never duplicate events.
- An upload batch saved by a page of an earlier session in the same browser (for
  example another tab started a new run) is not rejected: it is acknowledged and
  stored like events of a previous, unfinished participant, in
  `<uid>_<session>_INCOMPLETE.log` with an `incompleteExperiment` marker. A rejection
  would leave the browser retrying that batch forever and unable to send new events.
- A task is **Completed** when its canonical logs contain a `TaskEnded` event with a
  string-valued answer. An explicitly empty string is a submitted empty answer;
  an absent field or null/non-text value is not treated as a valid recorded answer.
  A run is **Completed** only when presented tasks 1, 2 and 3 all meet that rule.
  Conflicting task identities are flagged. Multiple answers are all retained and
  shown; none is silently selected as authoritative. `experimentFinished` separately
  confirms that final-save interaction. File existence and `rewardShown` alone do
  not prove completion. An incomplete run might still be in progress: the dashboard
  does not claim to know whether its browser is open.
- Full Task means all three tasks within **one run**. The full log is the canonical
  event view when available; task copies are not added. If absent, available logs
  are used with a visible warning. Differences between full/task copies are flagged;
  originals remain available in exports. Fallback file order is deterministic, not
  a claim about global event chronology.
- Metadata is written at run start; interaction logs upload while the child works and at
  task submission and experiment finish. The tablets' presence signal (see the live view) is
  not study data and is kept apart. Answers existing only in browser storage are not
  available to researchers.

## Index and data quality

`index.sqlite3` is disposable: with the app stopped, removing it rebuilds the index
from the configured source directories on the next authenticated data request.
Do **not** delete `research.sqlite3`, which stores settings history and login state.
The index checks directory entries at most every 30 seconds, or on **Refresh saved
data** / export, and reparses only files whose inode, size or modification time
changed. No browser request supplies filesystem paths. Symlinks and non-regular
files are rejected. Only direct `.log` and `.run.json` sources are considered.
The registry is deliberately not authoritative: the inspected archive had 96 logs,
but its registry referred to only 41 distinct task files and included repeated saves.

Overview requests read compact run summaries. Participant details load on demand;
individual run views load indexed event offsets in pages of 100. A source changed
since indexing produces a refresh message instead of reading stale offsets.
Malformed JSON, non-object records, incomplete final lines, conflicting identities,
unreadable sources and missing task/full files are surfaced without editing sources.
Lines over 1 MiB are not parsed into the UI; original bytes remain exportable. Up
to 50 line-level issues per file are indexed, with other file/run issues also shown.

## Dashboard navigation and downloads

The dashboard focuses on opening logs and downloading the selected participants
or a complete grade. Grade navigation offers **All participants**, **3rd Grade**,
**4th Grade** and **5th Grade**. The participant list is shown directly, without
participant search, status-filter cards, or a separate filtered-results download.
Old `q` and `status` URL/form parameters are ignored, so old links cannot hide rows.

Each participant row shows **Logs available** or **No saved data**, with the
completion ratio for any saved runs. Metadata without original log files is
labelled **Record without log files**. No saved data does not prove the student
has not started: the dashboard shows saved submissions. A school-year (or
year-and-session) view lists every child enrolled in that grade and year, so absent
children appear with **No saved data**, plus anyone with runs recorded in it.

A run that saved no log files (a double tap on Start, a wrong ID chosen first, a
device that failed before its first page uploaded) is listed and exported, but it
does not decide the participant's status or completion ratio. The row and the
participant page show it separately as **Started without saved data**. A run made
only of recovered `*_INCOMPLETE.log` events (from an earlier session or participant
on that device) is shown as **Recovered fragments** and does not decide the status
either. A run with partial data still counts as incomplete. **Visualize logs** opens
the participant's saved runs and their details. Log management remains in the
row's **More actions** disclosure.

Tick one or more participant checkboxes and use **Download selected** above the
list to receive their logs together in one ZIP. One checkbox selects that
participant's saved runs in the displayed grade/session/year scope. Participants
without downloadable logs cannot be selected. The button stays visible and becomes
enabled after selection in browsers supporting CSS `:has`; other browsers keep
server-validated submission available. The server rejects selections outside the
current view. A participant's individual download remains available on their
detail page.

**Download all [grade]** beside the grade navigation exports that grade's complete
history, including repeated and incomplete runs, across all years and sessions.
In **All participants**, **Download a full grade** offers the three grades. The
entire-grade export uses grade at collection, so earlier 4th-grade records remain
in the 4th-grade download even if a participant is now in 5th grade.

The session list can open a view scoped to a specific session or
school year. A compact context strip identifies that scope and offers **Show full
history**. Populated session views also retain **Download session**, covering all
participants in that grade/session and displayed year. Switching grade navigation
returns to complete history. **Refresh saved data** preserves grade/session/year;
the last index time is visible beneath it.

**All participants** includes the current collection and classified historical
records with a **Grade at collection** column. It retains recorded IDs outside
the current roster. Historical source collections remain separate participant
entries even when their IDs match. School years and current-grade differences
remain visible on rows. Records with unknown/conflicting identity are shown in a
separate disclosure. Unclassified archive records remain accessible through
`/dashboard?collection=legacy&grade=all`. The compatibility `visible` selection
export API remains available, but has no dashboard button.

The participant page has an **All sessions / Session N** dropdown. All sessions
shows only sessions with saved runs; an empty history shows one **No data** message.
Selecting a particular session can show its empty state. **Visualize logs** reveals
the selected session's saved runs, each with its own **Visualize logs** and
**Download** buttons. The session **Download** button exports that participant's
entire study session. Empty sessions have no actions. Technical identifiers remain under
**Technical details** on run pages. Run pages retain task tabs, original files and
paginated events. Each original file also has **Visualize logs** and **Download log**:
the individual viewer displays only that source file, in pages of 100 events, even
when it differs from the full log used for the combined run view. Event details are
expandable; malformed records and changed/unreadable sources show a message.
All viewers and downloads require researcher authentication.

**Manage logs** (next to **Visualize logs** in each row) opens a participant's run
list. Each run has a collapsed **Move run to Trash** control with a separate
confirmation button; this targets one run and all of its log files, rather than an
ambiguous participant row. Trashed runs are removed from dashboard views and all
downloads. The original files remain on disk and continue to be indexed; **Trash**
on the **Data and history** page lists them and offers **Restore**. This is a
reversible dashboard exclusion, not physical file erasure.

When a participant's runs are shown, each run has a checkbox: tick the ones you need
(for example the last two) and choose **Download selected runs** for one ZIP. The
server accepts only runs of that participant that are not in the Trash.

**Create** in Sessions asks for the class and date, with an optional custom name. It assigns the
lowest free number for that class and opens the new session's steps.
Each grade supports up to 100 sessions. Existing IDs, dates, participant ranges and
logs are preserved; the initial 1–3 sessions remain available. Numbered study
sessions are independent of the three tasks within each run.

### Removing an unused session

Open the session, expand **Remove session** at the bottom of its page and confirm.
Removal retains a tombstone (`removed: true`) in settings history,
reserving its number and ID and preserving its questions and participant exceptions.
It hides the session from normal calendars and new student eligibility. Other
sessions are never renumbered. **Removed sessions** provides restore, with a date
field to resolve any date conflict. Removed entries still count toward the existing
100-number limit per grade.

The server refreshes the index and checks original records before removing a
session, including metadata-only starts, trashed runs and classified historical
records. A session with records is protected; uncertain source availability also
blocks removal. No log files are erased. Removal and durable attempt admission
share an atomic settings check: either removal wins and START is rejected, or
START wins and removal is blocked, including while a sidecar is still unpublished.
#6 should extend this admission boundary when adding durable progress. Removing/cancelling a session with
collected data is not provided by this unused-session control.

**Study settings** shows one section at a time: **School year** or **Participants**.
School year is the entry view and applies to newly started runs. Links retain the
selected grade and language. A session's optional name can be changed later on its page
without changing the number or which runs belong to that session. The older ID-range
editor at `/dashboard/settings?section=participants` opens a saved setup view with readiness counts and ten participants per page.
**Need tasks** filters IDs whose selected session configuration is incomplete.
Choose **Edit setup** to edit only the selected grade's ID range; custom ID formatting
is optional. **Review changes** validates the draft without saving and opens a review
screen showing the proposed IDs and readiness for the selected session. **Back to editing** retains
the draft; **Save changes** applies it and returns to the saved setup view.
The other grades, school year and session calendars are preserved.
The review identifies IDs gaining or losing a complete assignment for the selected
session. The participant list shows exact IDs, assigned questions and any missing
date, incomplete questions or pending approval. A 3rd-grade roster is optional.
Student login lists roster IDs; the server checks the current Zurich date and that
participant's approved session assignment before creating a run. The start button
is disabled after the first tap, and submitting the same ID again before any task
was searched continues that run instead of creating a second one. A researcher save
at the same moment as a start is retried against the saved version rather than
refusing the child. Line breaks typed in a question are shown to children, in the
search-page reminder and in the researcher's student preview. Configuration is
shared across workers without an app restart. Started runs keep their questions,
metadata and order if settings later change.
Removing IDs from the current roster does not delete their collected logs.
Each save changes only its named setting, so editing a session does not change
the year or participant ranges.
Validation errors keep the relevant editor and entered values visible. Concurrent
edit conflicts also retain the submitted revision until **Reload saved settings**,
so retrying cannot silently overwrite another researcher's change. Every save
advances one shared settings version, so a save in another tab of the same browser
also causes this conflict; the message names both possibilities. Only the rejected
form keeps the old version: the page's other forms show the saved values and can
be used immediately. If a session is removed or moved to another class or school
year while its preparation details, questions or IDs are being edited, the save is
refused with the typed entries kept on screen and a link that opens the saved
session in a new tab; it never answers with a "not found" page.
Numbers and session IDs stay stable. Missing date fields in a settings submission
do not clear other sessions. Dates must be unique within a grade; different grades may
use the same date. Adding sessions and updating dates retain prior settings
revisions, reject stale simultaneous edits, and never edit original log files.

## Future experiments and schools

The current collection has the stable study ID `sol-longitudinal`. New V2 run
sidecars capture that ID; older records without it are interpreted as part of
this study. Exports identify the study for each run and use a study folder in the
ZIP. A run explicitly tagged with another valid study ID cannot enter this study's
participant list or grouped downloads. This protects repeated participant IDs
and session numbers from accidental cross-study analysis.

For a later experiment, use a separate study with its own stable ID and student
collection configuration. Within that study, researchers should filter by school,
grade, school year and session. Its configuration must include school identities,
grade labels, participant-ID rules and dated sessions scoped to that study. A new
run must capture study and school IDs, grade and year at collection. Reusing the
current study's settings for a different experiment would change how old records
are classified, so it is not a substitute for a new study.

The dashboard currently operates one configured study. Creating or activating
another study, adding schools and configuring its student questions are future
work that needs the actual experiment's details. The grade, session and download
controls are dropdowns so they can accept more choices without adding more tabs
or header buttons.

## Session topic

The **Tema della sessione** on a session's questions page decides what the children's app does
with that session: the search engine the children search, the line on "Cominciamo!", the clip or
picture after each question and the recap drawing. The app knows four topics, typed `spazio`,
`orecchio`, `costellazioni` and `muscoli`; case and extra spaces do not matter, and the other
accepted words are in `TOPIC_NAMES` in `search_app.py`. The field suggests the four words. Once
the page is saved, the line under it says what the app understood:

- "Tema riconosciuto: muscoli." Check that it names the topic you meant: `corpo umano` alone
  means orecchio.
- A warning that the children's search would show an error: either the app does not know the
  word (a typo), or the topic has no engine in the server's env file (`production_readiness.md`,
  "Search engines per theme").

Constellations and muscles have pictures instead of clips. **The question's box picks its picture**,
left to right as on the recap drawing, so a question must sit in the box of its picture:

| Tema | Domanda 1 | Domanda 2 | Domanda 3 |
|---|---|---|---|
| `costellazioni` | the constellation with the red star | the sun shining on the Earth | the rocket |
| `muscoli` | the boy seen from the side, with heart and intestine | the octopus with its hearts | the boy flexing his arm |

The children still meet the three questions in a random order; the picture follows its question.

## Permanent test IDs

`TEST-spazio`, `TEST-orecchio`, `TEST-costellazioni` and `TEST-muscoli` close the list on the
children's start page. Each is an experiment with one participant, itself, for developers to try
the whole app on the real server: it searches its topic's engine and plays its topic's animations,
when the topic has them. `TEST-spazio` and `TEST-orecchio` ask the questions of the 10 November
sessions, `TEST-costellazioni` and `TEST-muscoli` those of the 2 December sessions (4a and 5a, as
published on 26 November). Their theme stays the topic word, so they search the right engine even
when a session's topic text is longer. It works on any day
and needs no session, class or enrollment. Every start is a new attempt; **Ricomincia** in the
red PROVA banner leaves the current one. Test pages show that banner, so a wrong choice on a
child's tablet is noticed at once. A double tap on the start page still gives one attempt.

The questions are fixed in `research_dashboard/permanent_test.py`, not in the dashboard.
Test runs stay out of the results by where they are written: all their files go to
`logs-v2/test-runs`, with their own receipt journal, and the dashboard scans only the top of
`logs-v2`. They do not appear in Data and history, the live view, exports, session numbers or
any child's recap. Unsent test events that reach a child's browser go to the test folder, and a
child's unsent events that reach a test browser stay with the child. To read them on the server:

    docker compose exec search_app ls -la /app/logs/test-runs
    docker compose cp search_app:/app/logs/test-runs ./test-runs-copy

## Practice question

An adult opens the app, taps **Inizia**, sets the tablet's ID and hands the tablet over at "Facciamo
una prova!". Each group then tries the app once with one practice question on a topic no class
studies (volcanoes at first): the question with a first answer, the search, a page, the final
answer, and "Avete finito la prova!" with both answers next to a volcano. **Inizia** there starts
the run of that ID, and the experiment goes on as usual with "Cominciamo!".

**Nothing is saved.** Setting the ID does not start a run: the ID waits in the tablet's browser
session, so during the practice there is no participant, run or log. The practice's pages do not
load the logger, its answers stay in the browser's session until it ends, and it never appears in
Data and history, the live view, exports, recaps or session numbers. A screen recording is its only
record. The log, with `idSubmitted` first, begins when the practice is over.

**The ID on the tablet.** An ID without an approved session today is refused on the ID page, while the
adult still has the tablet. An ID that already has a run today continues it without the practice. If
the start fails after the practice, the group sees **Riprova** and keeps its ID. The test IDs'
**Ricomincia** skips the practice.

**A wrong ID, and between two classes:** reset the tablet, or it keeps its ID until its run is finished.
Hold the logo of the end page for three seconds, or open `/welcome?reset=1`. It worked if **Inizia** then
shows the list of IDs. An ID left from another day is forgotten by itself.

**Settings › Practice question** holds the topic, the question and an on/off switch, stored apart
from the study settings. A practice already under way keeps the question it began with. The page
shows whether the practice's search engine is set, and **Try a search** asks it a question as a
child would, to check that it answers about the topic. The picture on the last page is a volcano,
fixed in the app: a new topic needs a new picture from a developer
(`static/images/practice/volcano.webp`).

**Its search engine** is its own, in the same Google project and with the same credentials as the
others. The server's env file names it:

    VERTEX_PROVA_ENGINE_ID=…
    VERTEX_PROVA_DATA_STORE_ID=…

With either missing, or with the switch off, the run starts as soon as the ID is chosen. To
change the topic: create the new engine, change the two lines, restart the app, enter the new
question in the dashboard, and check it with **Try a search** or
`docker compose exec search_app python tools/check_search_engines.py --prova-query "…"`.

## Historical grade and school-year setup

Historical assignment editing is temporarily unavailable in Study settings. Rules
already saved in research state remain in force and are retained by all Study
settings saves. The dashboard still distinguishes grade at collection from the
current roster grade, and recorded V2 grades remain available without assignments.
Unclassified old archive records remain accessible through the authenticated
`/dashboard?collection=legacy&grade=all` route. New assignments cannot be made
through the dashboard until an archive management workflow is designed.

The stored assignment format specifies source collection, grade at collection,
school year in `YYYY/YYYY` format, inclusive date range, and exact participant-ID
range, with optional prefix and digit padding. Rules covering the same IDs, dates
and source collection cannot overlap. The same IDs can have different grades in
different years.

For last year's cohorts, assign the former 3rd-grade records to **3rd Grade** and
the former 4th-grade records to **4th Grade**, using the actual dates and IDs from
that collection. Today's roster can remain 4th/5th grade. No year boundaries or
historical ID ranges are guessed or configured automatically. Inspect the historical
collection before setting up the future archive workflow. Create dated sessions
for those earlier grades as needed; numbering remains stable and can continue
across school years.

A recorded grade or school year takes precedence over a later assignment. A
conflicting assignment is flagged on the run page and in exports; the source
metadata stays unchanged. Participant and run pages distinguish **Grade at
collection**, **School year**, and the current roster grade when different. The
manifest includes classification provenance, the assignment ID and settings revision.
Existing assignments retain their prior settings revision; no Study settings action
deletes or changes an assignment.

**Current school year** is captured only for newly started V2 runs. Changing it
does not relabel earlier runs. The page lists the school years already in the study;
saving the current year again changes nothing and says so. A session's own year
always follows its date, in settings as in preparation. Historical records from different source collections
remain separate participant entries, labelled **Historical records**, even if their
numeric IDs match. Linking those entries requires confirmation that the IDs identify
the same children across years; this feature does not make that assumption.

| Button | Location | Exact scope |
| --- | --- | --- |
| **Download log** | Original log files in a run/task view | One original `.log` file, downloaded directly with its original filename |
| **Download all logs in this view** | Above the participant list | Every participant with logs in the displayed grade/year/session |
| **Download selected** | Above the participant list | Only checked participant rows, including their saved runs within the displayed grade/year/session |
| **Download selected runs** | Participant page with runs shown | Only the ticked runs of that participant |
| **Download** (participant session) | Populated participant session | One participant, one numbered study session, all saved runs within the displayed school year |
| **Download session** | Context strip in a populated session view | All participants in that grade and selected study session, within the selected school year |
| **Download all [grade]** | Beside grade navigation | Grade at collection across its entire history, including classified archive records and runs with unmapped dates; independent of year/session context |
| **Download participant** | Participant heading | That participant's history in the selected collection, within the displayed grade/year filters |
| **Download** (run) / **Download run ZIP** | Populated session's run row / Full Task view | That single technical run, including its full/task logs and metadata |

All grouped downloads include repeated and incomplete runs, with each run kept
separate. Selecting a session or school year in the overview does not narrow the
grade downloads. Legacy remains a separate source archive with
its own authenticated participant, run and original-log download routes. Classified
archive records can join the grade/session exports without merging participant
identities. Session-wide downloads never combine similarly
numbered sessions from different grades, whose study dates may differ.

## Export implementation

Full run, participant study-session, grade study-session, participant, current-view selection and grade
downloads use the same disk-backed ZIP implementation. The archive contains original `.log` bytes
(JSON Lines, not renamed `.json`), applicable original run metadata, derived task
questions/answers, and `manifest.json`. A task ZIP includes only its original task
file(s) and selected-task metadata. If that original file is missing, the manifest
reports the gap; the full log is not passed off as an individual task file.
The existing task-ZIP endpoint remains available for compatibility; task pages
now offer original-file downloads instead.

Direct log downloads use authenticated, server-resolved run/source identifiers,
never browser-supplied filesystem paths. They stage and hash-verify the indexed
byte prefix on private temporary disk using the same capture helper as ZIPs.
Later appends are excluded, original bytes (including malformed/partial lines)
are preserved, and a replaced, modified or unreadable file returns a refresh/retry
error rather than sending different contents. Missing task files are shown as
missing; no task-only file is synthesized from the full log.

Folders include study ID, collection, grade, a safe participant component with a hash, stable
study-session ID (or unassigned), and unique run ID. Safe source names map back to
exact original filenames in the manifest. Repeated runs and unusual participant
IDs cannot collide. The manifest identifies the selected scope, source IDs, session
dates, recorded versions, available sessions, settings revision, missing answers and
files, data-quality issues, export time, schema version and per-source SHA-256 hashes.
It also records the requested collection/grade/study-session/participant/run scope
and explicitly confirms that repeated and incomplete runs are included.
It explicitly warns that full and task logs can contain the same events. Credentials,
Flask/browser session storage, index/auth databases, unrelated participants and
nonexistent diagrams are never exported.

Exports refresh the index, then stream its captured source byte prefixes into a private
temporary ZIP on disk, verifying their hashes against the indexed versions. New appends
after each indexed length are excluded. Each source prefix is staged on private temporary
disk and verified before it enters the ZIP; a replaced or modified prefix is omitted
and reported rather than risking a scope mismatch. Partial
last lines are preserved and flagged. Concurrent replacement/truncation/read errors
are reported. This is **not an atomic snapshot across full/task files**, nor a lock
on classroom collection. A file can change while a different file is captured;
manifests report changed sources. Derived metadata comes from the refreshed index.
Use a completed collection for analysis requiring a quiescent snapshot. Temporary
ZIP handles close when the response closes; allow disk space for one archive plus its
largest source file per concurrent download. No full class archive is accumulated in RAM.

## Diagram integration

Diagram generation is not implemented. This release does not generate
research results, accept uploads, or add an unused diagram service. The future
contract is documented in [research_diagram_contract.md](research_diagram_contract.md).

## Verification

Run from the repository root in an environment with Flask, Flask-Session,
Flask-WTF, cachelib, requests, pytest and Node installed:

```bash
python -m pytest -q logger/search-app/tests
```

Research tests use temporary synthetic data and stub the search backend when testing
student integration. No real participant files, credentials or external searches
are used or changed. The old Selenium modules are retired compatibility entry
points; their navigation and persisted-pageshow coverage now runs through
`tests/test_student_navigation_browser.py` with a temporary synthetic server.

`tests/test_editor_browser.py` reproduces the editor's timing races (autosave while
leaving, typing during load, two tabs, expired login and discarding recovery) in a
real browser. It starts its own temporary server with synthetic data. To require
these checks locally, install the pinned browser-test dependencies and matching
Chromium, then run:

```bash
python -m pip install --require-hashes -r logger/search-app/requirements.lock
python -m pip install -r logger/search-app/requirements-browser-test.txt
python -m playwright install --only-shell chromium
SOL_REQUIRE_BROWSER_TESTS=1 python -m pytest -q logger/search-app/tests/test_*browser.py
```

The **Dashboard browser regressions** CI job runs this required mode, including
browser system dependencies. Missing Playwright, a missing Chromium binary or a
browser launch failure fails the job. Ordinary local suite runs may still skip the
browser module when its dependencies are unavailable.

The additional UI modules cover scoped bulk selection, keyboard navigation,
unsaved edits in sibling forms, logout recovery, and navigation after preparation
validation errors.

Repeat the layout and long-question save/reopen/preview checks with WebKit:

```bash
python -m playwright install webkit
SOL_REQUIRE_BROWSER_TESTS=1 SOL_ACCEPTANCE_WEBKIT=1 python -m pytest -q \
  logger/search-app/tests/test_dashboard_acceptance_browser.py
```

Set `SOL_DASHBOARD_SCREENSHOTS` to a temporary directory to retain screenshots.
WebKit touch emulation complements physical iPad/Safari acceptance; it does not
replace it. Logout checks stored private copies and live/suspended-tab flags before
revocation; those flags contain timestamps only, never form text. A successful
sign-out notifies other editors and invalidates their recovery claims.



## Initial self-assessment (#6)

For each question, typing a nonblank first answer immediately shows “Secondo te, quanto è giusta la tua risposta?” with “Poco giusta”, “Abbastanza giusta” and “Giustissima”. There is no default. A typed answer requires a choice to confirm; clearing the text clears the choice. Confirmed “Non lo so” needs no assessment.

SQLite stores confidence as 1, 2 or 3 alongside the original first answer, or null for confirmed unknown and historical answers collected before this field existed. First-answer drafts save text and confidence together under the same revision and resume across browsers/workers. Search remains locked until confirmation. The canonical `OwnKnowledgeAnswerSubmitted` event includes `confidence`, `outcome`, `answerPhase: pre-search` and the existing attempt/session/task context. Identical retries do not duplicate the answer/event; a different confidence conflicts. Database upgrades do not infer historical confidence or rewrite previously queued/published events.

**Changing "Non lo so" (November 2026).** After confirming "Non lo so", a group can still choose **Cambia la mia risposta** and write an answer with its stars, once, until the question's first search. On that form the button beside **Conferma** reads **Non lo so**, as on the first form, and goes back keeping it. It is offered on the confirmed answer and in the search page's "La mia prima risposta" pop-up, and disappears with the first search. Nothing is overwritten: the original row in `progress_first_answers` and its `OwnKnowledgeAnswerSubmitted` event stay as they were. The written answer is stored beside them in `progress_first_answer_changes` and logged as `OwnKnowledgeAnswerChanged` (`previousOutcome: unknown`). The first search of each question is noted in `progress_first_searches`. From then on the written answer is the first answer on the recap and in the dashboard, which marks it "first “Non lo so”, changed before searching". Neither table changes the schema version, so an older image still opens the database.

The current progress schema is 6. It also provides internal storage for recap drafts/revisions and source-snapshot repeats, with the UI and authorization controls left to #9/#15. Reward assets no longer affect question-set eligibility. See [Issue #6 handover](issue6_handover.md) for the API contracts and acceptance boundaries.

## Session question contract for progress saving (#6)

The additive JSON configuration keeps `schema_version: 1` and the existing
append-only settings revisions. This JSON format version is separate from
`research.sqlite3`'s SQLite `PRAGMA user_version`, currently **2** for the permanent
registry and annual-enrollment schema. Each `sessions` entry may contain:

```json
{
  "id": "grade-4-session-1",
  "grade": "4",
  "number": 1,
  "date": "2026-10-15",
  "name": "Nature",
  "question_set": {
    "theme": "Rivers",
    "approved": true,
    "metadata": {"condition": "shared"},
    "questions": [
      {"id": "river-name", "topic": "River names", "question": "Name a river."},
      {"id": "river-source", "topic": "River sources", "question": "Where does it begin?"},
      {"id": "river-mouth", "topic": "River mouths", "question": "Where does it end?"}
    ]
  },
  "participant_questions": {}
}
```

`participant_questions` maps exact participant ID strings to full question-set
objects of the same shape. Absent exceptions inherit the shared set; an explicit
incomplete exception never inherits it. Question IDs are stable source identities;
`presented_number` and existing positional `topic_id` remain distinct. Optional
set/question `metadata` objects preserve experimental conditions. Loading a legacy
library set preserves its condition columns and source question identity; it never
copies the old participant ID or approves the assignment automatically.

Use `research_dashboard.study_config.assignment_for(settings, uid, session_id)` to
inspect an assignment and its `ready`/`problem` fields. Use
`scheduled_assignment(settings, uid, now=None)` for student eligibility. It returns
only today's approved assignment in Europe/Zurich, including copied `session`,
`question_set`, renderer `topics`, `source`, and `settings_revision`. It reads no
process-local cache: callers obtain the latest `State.settings()` revision per
operation. Settings saves use atomic SQLite revision checks; a stale editor must
reload and retains its draft without overwriting another researcher's save.

The authenticated editor lives at `/dashboard/settings/questions/<session_id>`;
`?participant=<exact ID>` edits an individual exception. Library loading is an
unsaved draft. Signed form drafts preserve selected IDs and metadata across workers.
Use **Save draft** to persist incomplete work, **Save draft and return to session**
to persist and leave the editor, and **Approve questions** when the assignment is
complete. A saved draft is stored separately: the approved questions stay available
to children until **Approve questions** replaces them for new starts (attempts
already started keep their original questions). **Discard working draft** returns
to the approved version. Session settings and the selected session overview show the
approved questions, any working draft and a link to resume the editor without retyping.

While typing, the editor keeps a private recovery copy on the server for 8 hours
(this browser only; logout deletes it). Switching language, reloading or signing in
again after the 30-minute idle logout offers the unsaved text back. If the login has
expired, saving is held back and the text stays on the page until you sign in again
in another tab; the ID, session-detail and enrollment forms do the same through a
login check (`GET /dashboard/session`) before submitting. Leaving the page is allowed
without a warning only once the text currently on screen is stored; a second tab
never overwrites or clears another tab's newer copy. The copy is never part of study settings or exports.
The displayed current setup remains separate from immutable historical run labels.
Loading a library choice displays **Unsaved changes** until explicitly saved.
After a settings conflict, **Use this text with the current version** also brings
back the copy's question IDs and condition metadata (for example a reused set's
high-interest question), but only if nobody changed this session's questions since
the copy was made. Otherwise saving is refused once with an explanation; saving
again keeps the text without those conditions, so load the set again to keep them.

Individual reuse choices are grouped by normalized topic and question wording,
ignoring case and repeated whitespace. Experimental variants remain separate
complete-set choices. Standalone copying preserves common source metadata; when a
complete set's explicit condition is already selected, an unambiguous matching
source retains that condition. Conflicting source metadata is never chosen arbitrarily.
Only saving creates a settings revision. Approval requires three complete questions;
puzzle media are optional and missing media use the ordinary completion controls.
Student pages receive only their current question, never future session assignments.
Question editor POSTs allow up to 4 MiB for signed metadata drafts; other dashboard
forms retain their 64 KiB limit. Each metadata object remains limited to 32,000
serialized characters and is validated before saving.

New `.run.json` sidecars include `study_session_snapshot`, `question_set_snapshot`,
`assignment_source`, stable per-task `question_id` and `question_metadata`, alongside
the existing `tasks`, `task_order` and log identity. These snapshots are immutable.
#18 also stores this snapshot in `study_attempts` at START. #6 should extend that
record instead of creating a second source of attempt identity; #15's authorized
reset/repeat must reuse the source attempt's original snapshot/order instead of
resolving the latest settings. Durable resume, repeat authorization and completion
gating belong to #6/#15 and are not supplied by this configuration change.

Issue #14 validation: 212 automated tests passed, including settings races, stale
and tampered drafts, library provenance, metadata boundaries, student flow,
historical snapshots and existing logging contracts. The offline checker reported
no warnings on synthetic FULL/per-task logs from complete three-question runs.
The editor and readiness were also checked in a browser using synthetic data.
The two pre-existing Selenium suites were not run; external search was stubbed.

## Annual enrollment and developer handover

Use **Permanent participants → Prepare the next school year** to review promotion.
IDs remain permanent; earlier enrollments and session years are preserved. Individual
changes and inactive status also require a review before saving. Grade 5 IDs stay
reserved even when there is no next-year enrollment. Historical identity links
can be revoked while preserving source records and an audit trail.

The [dashboard integration guide](dashboard_integration.md) describes the source
contracts for Samuele’s progress work, schema migration, supported deployment
topology and remaining work in #6/#15/#17.
