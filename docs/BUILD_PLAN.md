---
title: "ARCₓ build plan: from one laptop to county scale"
subtitle: "An executable plan for Claude Code, in small pull requests"
date: "8 December 2026 · for ARC<sub>x</sub> v0.18.0 (repo snipher-marube/arcx)"
---

# 1. How to use this document

This plan is written for an AI coding agent (Claude Code) and the humans who review its work. It turns the product and scaling design for ARC<sub>x</sub> into an ordered list of small, reviewable pull requests (PRs). The design documents behind it (costs, Kenyan context, target architecture) are kept outside the repository; each PR below carries the reasons it needs.

**For the human.** Start each session with the prompt in section 2. Review and merge one PR before the agent starts the next one that depends on it.

**For the agent.** Treat this document as the source of truth for *what* to build and in *what order*. Treat the repository's own docs (`docs/PEDAGOGY.md`, `docs/ARCHITECTURE.md`, `docs/CHILD_SAFETY.md`, `CONTRIBUTING.md`) as the source of truth for *how*. Where they disagree, or a PR needs context that is in neither, stop and ask.

# 2. Starter prompt for each Claude Code session

Copy this into Claude Code, replacing `<PR-ID>`:

```text
Read docs/BUILD_PLAN.md, CONTRIBUTING.md, docs/ARCHITECTURE.md,
docs/PEDAGOGY.md and docs/CHILD_SAFETY.md.

Implement <PR-ID> from the build plan, and only that PR.

1. Confirm its dependencies are merged on main. If not, stop and tell me.
2. Write a short plan: files you will change, tests you will add, and any
   decision the plan marks "HUMAN DECISION". Ask me about those first.
3. Create a branch named as the plan says, from the latest main.
4. Implement with tests. Keep the diff small; split if it grows past
   about 400 changed lines (excluding generated files and locale strings).
5. Run make lint, make test, and (if the frontend changed) npm test and
   make build. Fix failures.
6. Update docs and the checkbox for this PR in docs/BUILD_PLAN.md.
7. Open a PR using .github/PULL_REQUEST_TEMPLATE.md, with a Conventional
   Commit title, and list the acceptance criteria with how each was met.
```

To find the next PR: "Read docs/BUILD_PLAN.md and tell me which PRs are ready to start (all dependencies merged), in plan order."

# 3. Ground rules for the agent

## 3.1 The five rules no PR may break

1. **Maths in code, language in the model.** Correct answers, mistake detection and mastery are computed in code. The model never decides correctness. Model output is checked in code before a child sees it.
2. **Offline first.** No runtime dependency on the internet: no CDNs, cloud APIs, telemetry, analytics, crash reporting or online voices. Every new dependency must work offline and be bundled.
3. **Child safe by default.** No accounts for learners. Nicknames are letters only. No personal data leaves the device or hub unless a PR in this plan explicitly allows it, and then only as described.
4. **Small and cheap.** Must run on a 4 GB Raspberry Pi 5 or a 4-8 GB CPU-only laptop. No GPU. The hub must work with no model installed.
5. **Teach, don't just answer.** Right level not right grade, hints not answers, mastery before moving on.

## 3.2 Working conventions (from CONTRIBUTING.md)

- One PR per plan item. Branch from `main` with the prefix given (`feat/`, `fix/`, `docs/`, `content/`, `chore/`, `test/`) followed by the PR-ID in lowercase, for example `feat/pr-01-hub-host-setting`.
- Conventional Commit titles, for example `feat(hub): add ARCX_HOST setting (PR-01)`.
- Routers hold HTTP only; services hold logic and never import FastAPI; routers never call Ollama directly.
- Settings live in `backend/config.py` with a comment explaining each, and are documented in `docs/SETUP.md`.
- New database changes go through the migration framework from PR-03, never ad-hoc `ALTER TABLE`.
- Tests: pytest for the backend (Ollama always mocked), Vitest and Vue Test Utils for the frontend. Every new endpoint gets success and failure tests. Every new service function gets unit tests.
- New Python dependencies go in `backend/pyproject.toml` with `uv lock`; new npm dependencies need a one-line justification in the PR. Prefer the standard library.
- Never commit real learner data, recordings or photos.
- Keep `docs/ARCHITECTURE.md`, `docs/API.md` and `docs/ROADMAP.md` current in the same PR.

## 3.3 When to stop and ask a human

Stop and ask, without guessing, when:

- the plan marks a step **HUMAN DECISION**;
- a change would send any data off the hub or device;
- a change alters the mastery rule, the placement algorithm or child-facing wording in a way the plan doesn't describe;
- a new dependency is larger than 5 MB, needs a native build, or has a non-permissive licence;
- tests fail for reasons outside the PR's scope;
- the PR would exceed about 400 changed lines and can't be split cleanly.

## 3.4 Definition of done for every PR

- [ ] Acceptance criteria in this plan are met and listed in the PR body.
- [ ] `make lint`, `make test` pass; `npm test` and `make build` pass if the frontend changed.
- [ ] Works fully offline; no new network calls (except where the PR says so).
- [ ] Existing databases upgrade without data loss (migration test included if the schema changed).
- [ ] Child-facing text reviewed against `docs/CHILD_SAFETY.md`.
- [ ] Docs updated, and this PR's checkbox ticked in `docs/BUILD_PLAN.md`.

# 4. Milestones and gates

| Milestone | Proposed timing | Goal | Gate to pass before the next milestone |
| --- | --- | --- | --- |
| M1 Foundations | Dec 2026 to Jan 2027 | One hub serves a class over local Wi-Fi | 40 simulated clients, p95 under 300 ms, no lost answers in a power-pull test |
| M2 One-school pilot | Term 1 2027 | Teachers and learners use it weekly | 70% of pilot teachers use the companion weekly; DPIA approved |
| M3 County pilot | Term 2 2027 | Packs and reports move between schools and a county | Pre/post gains measured against a baseline |
| M4 Scale and beyond | Term 3 2027 onward | Many schools set up without developers | County agrees to expand |

Dates are proposals; BLWI confirms them against team size.

# 5. The PR backlog

Each PR lists: **Depends on**, **Branch**, **Why**, **Scope**, **Acceptance criteria** and **Tests**. Size is S (under 150 lines), M (150-400) or L (should be split if it grows).

## M1 Foundations

### [x] PR-01 Hub mode: configurable host and LAN access (S)

- **Depends on:** PR-02 (build PR-02 first). **Branch:** `feat/pr-01-hub-host-setting`
- **Why:** `backend/launcher.py` binds to `127.0.0.1`, so other devices can't connect.
- **Scope:** add `ARCX_HOST` (default `127.0.0.1`) and `ARCX_PORT` to `config.py`; use them in `launcher.py` and `make start`. When the host is not loopback, refuse to start unless `ARCX_ADMIN_PIN` (PR-02) is set, with a message saying why; otherwise log the LAN URL(s) at startup and allow same-origin requests from LAN clients (the built frontend is served by FastAPI, so CORS is not needed for it). Document hub mode in `docs/SETUP.md`.
- **Acceptance:** default behaviour unchanged; with `ARCX_HOST=0.0.0.0` and no PIN, the launcher exits with that message; with a PIN, a second device on the same network can open the app and complete a lesson.
- **Tests:** settings parsing; launcher uses the configured host (unit test with the bind call mocked); non-loopback host without a PIN is refused.

### [x] PR-02 Grown-ups PIN for hub mode (M)

- **Depends on:** none. **Branch:** `feat/pr-02-grownups-pin`
- **Why:** once PR-01 lets other devices connect, any child on the hub's Wi-Fi could open class progress or delete learners. The PIN must exist before the hub is reachable.
- **Scope:** optional `ARCX_ADMIN_PIN` setting (4-8 digits; unset = no PIN, as today). Endpoint `POST /api/hub/unlock` returns a short-lived signed token (HMAC, stdlib only). Protect destructive and teacher endpoints (`DELETE /api/learners/*`, `/api/overview`, placement re-run) with a dependency that requires the token only when a PIN is set. Frontend: a PIN pad before "For teachers and parents" when the backend reports a PIN is required. Rate-limit wrong PINs.
- **Acceptance:** with no PIN, nothing changes; with a PIN, protected endpoints return 401 without a valid token and the UI asks for the PIN once per session.
- **Tests:** token issue and expiry; protected vs unprotected endpoints; frontend PIN pad component.

### [x] PR-03 Database migration framework (M)

- **Depends on:** none. **Branch:** `chore/pr-03-db-migrations`
- **Why:** `services/db.py` uses `_ADDED_COLUMNS` and `PRAGMA user_version` (currently 6). Upcoming changes need ordered, tested migrations.
- **Scope:** `backend/services/migrations/` with numbered Python migration functions (`0007_*.py` onward), each running in a transaction; `Database.init()` applies pending ones in order and records `user_version`. Move existing `_ADDED_COLUMNS` behaviour into the baseline. Back up the database file before migrating (`arcx.db.bak-<version>`).
- **Acceptance:** a version-6 database from v0.18.0 upgrades with no data loss; a fresh database ends at the latest version; a failing migration leaves the database unchanged.
- **Tests:** fixture database at version 6 (built by the test, not committed real data); idempotency; rollback on failure.

### [x] PR-04 Schools and classes (M)

- **Depends on:** PR-03. **Branch:** `feat/pr-04-schools-classes`
- **Scope:** migration adds `schools(id, code, name)` and `classes(id, school_id, code, grade, year, name)`; on upgrade, create one default school and class and attach all learners. `learners` gains `class_id`. CRUD API `/api/classes` (protected by PR-02 when a PIN is set). Learner picker filters by class when more than one class exists. Class view scoped to a class.
- **Acceptance:** single-class installs look exactly as before; a hub with two classes shows each class's learners and overview separately.
- **Tests:** migration; API; picker with one vs several classes.

### [x] PR-05 Stable learner IDs (M)

- **Depends on:** PR-04. **Branch:** `feat/pr-05-learner-uuid`
- **Why:** integer ids and globally unique nicknames block multi-device sync.
- **Scope:** migration adds `learners.public_id` (UUID4, unique) and `learners.learner_code` (6 characters, unambiguous alphabet, unique per school); nickname uniqueness becomes per class. API accepts and returns `public_id` alongside `id` (keep `id` working for one release; mark it deprecated in `docs/API.md`). Frontend switches to `public_id`.
- **Acceptance:** two learners named "Amina" can exist in different classes; old clients still work with integer ids.
- **Tests:** migration fills ids for existing learners; uniqueness rules; API both ways.

### [x] PR-06 Attempt events ready for sync (S)

- **Depends on:** PR-05. **Branch:** `feat/pr-06-attempt-events`
- **Scope:** migration adds to `attempts`: `device_id`, `session_id`, `seq` (monotonic per device, kept and sent by the device), `pack_version` (nullable). The existing `attempts.misconception` column already holds the misconception id, so no `misconception_id` column is added. Clients send a persistent `device_id` (generated once, kept in localStorage). Attempts become append-only (no updates); a repeated `device_id` + `seq` is refused.
- **Acceptance:** every new attempt has these fields; existing rows are valid with nulls.
- **Tests:** migration; seq increases per device; misconception id recorded when the checker names one.

### [x] PR-07 Durable answers and power-cut safety (S)

- **Depends on:** PR-03. **Branch:** `fix/pr-07-durability`
- **Scope:** confirm WAL mode and set `PRAGMA synchronous = NORMAL` (or FULL if tests show loss); ensure the answer endpoint commits before responding. Add `scripts/power_pull_test.py` that runs answers in a subprocess, kills it with SIGKILL at random points and checks that every acknowledged answer is stored.
- **Acceptance:** 100 kill cycles lose no acknowledged answer and never corrupt the database.
- **Tests:** the script runs in CI on Linux (reduced to 20 cycles).

### [x] PR-08 Load test for a classroom (S)

- **Depends on:** PR-01. **Branch:** `test/pr-08-load-test`
- **Scope:** `scripts/load_test.py` using `httpx` async: N simulated learners (default 40) each pick a learner, get problems, answer (some wrong), ask hints, with think time. Reports p50/p95 latency and errors. Document results for a laptop and, when available, a Pi 5 in `docs/INSTALL.md`.
- **Acceptance:** script runs with `make loadtest`; results table added to docs. Gate 1 needs p95 under 300 ms with 40 clients.
- **Tests:** a smoke run with 3 clients in CI.

### [x] PR-09 Offline web app (PWA) (M)

- **Depends on:** PR-01, PR-06. **Branch:** `feat/pr-09-pwa`
- **Scope:** web app manifest and a service worker (hand-written or a Vite PWA plugin that bundles everything locally; HUMAN DECISION if adding a dependency) that caches the app shell and static assets. Answers made while the hub is unreachable are queued in the browser (localStorage, not IndexedDB: a small queue that works the same over plain http) with their `device_id`/`seq` and replayed when it returns; the UI shows a small "saved, will send" state. No external URLs anywhere in the build.
- **Acceptance:** with the hub stopped mid-lesson, a learner can finish the current problem, and the answer reaches the hub when it restarts; the app installs to an Android home screen.
- **Tests:** queue and replay logic unit-tested; build output scanned for `http(s)://` external URLs (test fails if found).

### [x] PR-10 Internationalisation foundation (M)

- **Depends on:** none. **Branch:** `feat/pr-10-i18n`
- **Scope:** move all child- and teacher-facing UI strings to `frontend/src/locales/en.json` with a tiny in-house `t()` helper (no new dependency unless HUMAN DECISION). Backend child-facing strings (feedback, hints, misconception feedback) get message keys and an `en` catalogue in `backend/locales/`. Add `language` to learners (default `en`) via a migration. Read-aloud uses the learner's language.
- **Acceptance:** no visible change in English; a test fails if a component contains a hard-coded user-visible string.
- **Tests:** helper; key coverage test (every key used exists).
- **Split into four PRs** (too big for one): **10a** `t()`, `en.json`, the hard-coded-text and key tests, learner screens ✅ · **10b** teacher screens, and the test covers every component ✅ · **10c-1** backend catalogue: problem questions, day and shape names, fixed feedback, next-skill and placement words ✅ · **10c-2** the hint ladder (misconception wording moves once, to PR-12's YAML) ✅ · **10d** `learners.language` migration, read-aloud by language ✅.

### [ ] PR-11 Kiswahili catalogue (content) (M)

*Skipped for now (8 December 2026): waiting for a Kiswahili reviewer.*

- **Depends on:** PR-10. **Branch:** `content/pr-11-kiswahili`
- **Scope:** `sw.json` and backend `sw` catalogue. Each string carries a `review` flag; machine-drafted strings are marked `needs-teacher-review` and are not shown to children until a teacher clears them (fall back to English). Language toggle on the learner picker. **HUMAN DECISION:** who reviews the Kiswahili.
- **Acceptance:** a learner set to Kiswahili sees reviewed Kiswahili strings and English for unreviewed ones.
- **Tests:** fallback logic; catalogue keys match English.

### [x] PR-12 Misconception catalogue as reviewable data (M)

- **Depends on:** PR-10. **Branch:** `content/pr-12-misconception-catalogue`
- **Why:** misconceptions already exist in `services/answer_checker.py` (`Misconception` with `id`, `feedback`, `hint`, `teacher_note`, and `RULES`), but the wording is in code and coverage isn't enforced.
- **Scope:** move `feedback`, `teacher_note` and a new `class_activity` field to `backend/misconceptions/*.yaml` keyed by the existing ids (one file per sub-strand, like `skills/`). Detection rules stay in code. Loader validates that every rule id has a YAML entry and vice versa. Add a CI check reporting skills with fewer than 3 misconceptions (warning now, error from M2). Add `make misconceptions` to print coverage.
- **Acceptance:** behaviour unchanged; teachers can edit wording without touching Python; coverage report lists gaps.
- **Tests:** loader validation; every rule has a test case producing it.

**Gate 1 check:** PR-07 and PR-08 results meet the targets on reference hardware. Record results in `docs/INSTALL.md`.

## Side track: interface restyle

One look for two kinds of user: the children's screens stay big, warm and simple; the grown-ups' screens get a dense app frame. Icons are inline line drawings (`components/Icon.vue`), never emoji; counting pictures and avatars stay emoji, as content. No web fonts or remote files.

- [x] **UI-1** Shared tokens and icons, the grown-ups' frame (sidebar), and the Class progress dashboard with the mark book
- [x] **UI-2** Teach the class, Station timer and Worksheet inside the frame (drop their own Back buttons)
- [x] **UI-3** Learner screens: picker, lesson, placement, My path, Ask (button and label emoji become line icons; rewards and pictures stay emoji)

## M2 One-school pilot

### [x] PR-13 Fill misconception gaps, Grades 1-3 (content, several small PRs) (M each)

- **Depends on:** PR-12. **Branch:** `content/pr-13x-<substrand>`
- **Scope:** one PR per sub-strand until every skill has at least 3 misconceptions with detection rules, child feedback, teacher note, class activity and tests. Priorities: teen-number reversal (17 vs 71), counting the start number when counting on, quarter past vs quarter to, coin totals, place-value side-by-side digits.
- **Acceptance:** coverage check turns into an error and passes.
- **Done:** **13a** whole numbers: teen numbers written backwards (17 → 71) and as ten then ones (17 → 107); `count-to-20` now has 3. **13b** time: the day in the question or one day too far, minutes given for the hour (half past 3 → 30), the end time given for a duration; every time skill now has 3. **13c** money: a coin counted twice (KSh 10 + 5 + 1 → 21); both coin-counting skills now have 3. **13d** shapes: a turned shape misnamed, sides off by one, one side missed, a circle given corners, and miscounted lines; every shapes skill now has 3. **13e** fractions: a bigger number instead of sharing (½ of 6 → 12), and equal parts called not equal; every fractions skill now has 3. **13f** patterns: another step than the pattern's (5s answered in 2s), and the number before the gap copied; both pattern skills now have 3. **13g** a ten too many or too few in sums of whole tens; every skill now has 3, and the coverage check is an error (tests and CI).

### [x] PR-14 Weekly plan service for teachers (M)

- **Depends on:** PR-04, PR-12. **Branch:** `feat/pr-14-weekly-plan`
- **Scope:** `services/weekly_plan.py` builds up to three groups per class from progress and recent misconceptions (reuse the overview grouping), each with: skill, learners, the main misconception, a plain-language sentence, and suggested activities (Teach the class skill, worksheet, class activity from PR-12). Endpoint `GET /api/classes/{id}/plan`.
- **Acceptance:** deterministic output for a fixed dataset; explanations come from the catalogue, not the model.
- **Tests:** grouping edge cases (empty class, everyone mastered, one learner).

### [x] PR-15 Teacher companion UI (mobile-first) (M)

- **Depends on:** PR-02, PR-14. **Branch:** `feat/pr-15-teacher-companion`
- **Scope:** a phone-sized screen showing this week's plan, with one tap to start Teach the class or open the worksheet on the classroom screen (same hub). Behind the PIN. Works at 360 px width.
- **Acceptance:** a teacher can go from opening the companion to a running Teach the class lesson in 3 taps.
- **Tests:** component tests; viewport snapshot at 360 px.

### [x] PR-16 Bundled audio with fallback (M)

- **Depends on:** PR-10. **Branch:** `feat/pr-16-bundled-audio`
- **Scope:** audio manifest mapping message keys and number words to Opus files under `frontend/public/audio/<lang>/`; player uses a file when present and falls back to on-device TTS. Add a script to report missing recordings. **HUMAN DECISION:** recording budget and voice actors; until then, ship the mechanism with a handful of sample files.
- **Acceptance:** with audio files present, read-aloud plays them offline; with none, behaviour is as today.
- **Tests:** player fallback logic; manifest validation.

### [x] PR-17 Assessment model and item bank (M)

- **Depends on:** PR-03, PR-05. **Branch:** `feat/pr-17-assessments`
- **Scope:** migration adds `assessments(id, learner_id, kind[pre|post], term, started_at, finished_at)` and `assessment_items`. A fixed, versioned item bank in `backend/assessment/items.yaml` with EGMA-style subtasks (number identification, quantity discrimination, missing number, addition, subtraction) per grade, answers computed in code. Assessment answers never count towards mastery or practice.
- **Acceptance:** an assessment can be started, answered and scored via the API; scores per subtask returned.
- **Tests:** scoring; separation from mastery.

### [x] PR-18 Assessment flow and term report (M)

- **Depends on:** PR-15, PR-17. **Branch:** `feat/pr-18-term-report`
- **Scope:** learner-facing assessment screen (no hints, no feedback beyond "thank you"); teacher starts pre or post for a class. Printable term report per class (browser print to PDF): minutes practised, skills mastered, top misconceptions, pre/post change per subtask.
- **Acceptance:** report prints on A4 with no cut-off; no learner full names (nicknames only).
- **Tests:** report data service; print layout snapshot.
- **Split:** **18a** backend: start for a class, the child's open assessment, report data (`/api/classes/{id}/report`). **18b** frontend: assessment screen, start buttons, printable report.

### [x] PR-19 HTTPS on the hub (S)

- **Depends on:** PR-01. **Branch:** `feat/pr-19-hub-https`
- **Scope:** optional self-signed certificate generated on first hub start (stdlib or `cryptography`; HUMAN DECISION if a new dependency), served when `ARCX_HTTPS=1`. Document trusting it on Android.
- **Acceptance:** PWA installs over HTTPS on the hub's address.

### [x] PR-20 Pilot usage summary (S)

- **Depends on:** PR-06. **Branch:** `feat/pr-20-usage-summary`
- **Scope:** head-teacher page: minutes practised and sessions per class per week, computed on the hub. No data leaves the hub.
- **Acceptance:** numbers match a fixture dataset.

**Gate 2 check:** pilot usage and the DPIA (a human task) are complete before M3 starts.

## M3 County pilot

### [x] PR-21 Pack format and signing tool (M)

- **Depends on:** PR-03. **Branch:** `feat/pr-21-pack-format`
- **Scope:** spec in `docs/PACKS.md`: `.arcxpack` = zip with `manifest.json` (id, kind[content|audio|app], version, min_app_version, languages, sha256 per file) plus payload and an Ed25519 signature of the manifest. CLI `python -m tools.pack build|sign|verify`. Keys are never committed; the public key is bundled in the app. **HUMAN DECISION:** key custody. **Decided:** one offline maintainer key; signatures with PyNaCl (see `docs/PACKS.md`).
- **Acceptance:** a tampered file or manifest fails verification.
- **Tests:** build, sign, verify, tamper cases.

### [x] PR-22 Pack import, activation and rollback on the hub (M)

- **Depends on:** PR-21, PR-02. **Branch:** `feat/pr-22-pack-import`
- **Scope:** `services/packs.py` imports from an upload or a USB path, verifies, unpacks to a versioned folder, switches atomically, keeps the previous version for rollback. Skills, misconceptions, stories, feedback lines and audio load from the active pack, falling back to the bundled defaults. Admin UI to import, list and roll back.
- **Acceptance:** importing a newer content pack changes problems and stories without restarting; rollback restores the previous one.
- **Split:** **22a** import, activation, rollback, API, skills from the pack. **22b** admin UI. **22c** stories, feedback lines, misconception wording and audio from the pack.

### [x] PR-23 Content studio CLI and model-optional hubs (M)

- **Depends on:** PR-21. **Branch:** `feat/pr-23-content-studio`
- **Scope:** reuse `services/word_problems.py` and `services/feedback_lines.py` in `python -m tools.studio` to generate, check and export stories and feedback lines into a content pack on a machine with Ollama. On hubs, `STORY_TARGET_PER_SKILL=0` and `FEEDBACK_TARGET_PER_SITUATION=0` become the hub defaults and the app starts cleanly without Ollama.
- **Acceptance:** a hub with no Ollama shows pack stories and varied feedback lines.

### [x] PR-24 Outbox and class aggregates (M)

- **Depends on:** PR-06, PR-17. **Branch:** `feat/pr-24-outbox`
- **Scope:** `services/aggregates.py` computes per class per week: active learners, minutes, mastery counts per skill, top misconception ids, pre/post averages. Suppress any class or cell with fewer than 5 learners. Results go into an `outbox` table. No names, nicknames or learner ids in aggregates.
- **Acceptance:** a test asserts no nickname, `public_id` or `learner_code` appears in any outbox payload.

### [x] PR-25 Signed export and USB transfer (M)

- **Depends on:** PR-24, PR-21. **Branch:** `feat/pr-25-exports`
- **Scope:** export the outbox as a signed, encrypted file (hub key pair; county public key bundled). Admin UI: "Export to USB" and "Upload now" (when online, to a configured county URL). Mark exported rows. **HUMAN DECISION:** this is the first PR that sends data off the hub. Requires the DPIA, ODPC registration and county agreement. Update `docs/CHILD_SAFETY.md` in the same PR.
- **Acceptance:** export is off by default; county import of the same file twice creates no duplicates.
- **Built off by default** (no county key or URL ships). Switching it on still waits on the DPIA, ODPC registration and county agreement.

### [x] PR-26 County store and dashboard (L, split) (L)

- **Depends on:** PR-25. **Branch:** `feat/pr-26x-county-*`
- **Scope:** a separate small service in `county/` (FastAPI and SQLite or Postgres, HUMAN DECISION on hosting) that imports exports, de-duplicates by export id, and shows per-school and per-class dashboards with low-use alerts. Split into import, storage, and dashboard PRs.
- **Acceptance:** dashboard numbers match the hub's aggregates for a fixture.
- **Decided:** SQLite (one file, same stack as the hub). **Split:** **26a** the service, storage and import (USB files, CLI and `POST /api/imports`; registered hub keys; de-duplicated by file SHA-256 and by (hub, kind, ref)). **26b** dashboards and low-use alerts (password-protected server pages; low use is under `COUNTY_LOW_USE_SHARE` of learners practising in a class's latest week).

### [x] PR-27 Encryption at rest on hubs (M)

- **Decided:** disk encryption on the hub image, not SQLCipher: LUKS2 on the data partition, no app change. **Done as:** `packaging/hub/` (`arcx-data-key`, `arcx-data-open`, `arcx-data.service`), installed by the image (PR-30). The key is HMAC-SHA256 of the Pi 5's OTP private key (or a secret file elsewhere); the hub unlocks itself at boot. Plain partitions are encrypted in place on first boot, keeping their data. CI checks it on a loop-file disk and runs Gate 1's load test on it. **Protects** a lost or stolen SD card, not a stolen hub (it unlocks itself, as it must with no keyboard).
- **Depends on:** PR-03. **Branch:** `feat/pr-27-encryption-at-rest`
- **Scope:** **HUMAN DECISION:** SQLCipher (native dependency) or file-system encryption on the hub image. Implement the chosen option with key derivation from a hub secret, and a migration path for plain databases.
- **Acceptance:** the database file is unreadable without the key; performance stays within Gate 1 targets.

### [x] PR-28 Retention and deletion (S)

- **Depends on:** PR-04. **Branch:** `feat/pr-28-retention`
- **Scope:** configurable end-of-year deletion of attempts and learners per class (default on), with a clear admin warning and an export-first option.
- **Acceptance:** retention job deletes only past-year data and logs counts.
- **Decided:** past year is by class year (existing and new classes get the current year; a teacher keeps a class by moving its year on). With county export on, a class waits until its summaries are exported.

### [x] PR-29 Updates through the hub (S)

- **Depends on:** PR-22. **Branch:** `feat/pr-29-hub-updates`
- **Scope:** app-update packs install through the pack manager; `services/updates.py` checks the hub, not GitHub, when in hub mode.
- **Acceptance:** clients on the hub get a new frontend after an app pack is imported, with no internet.
- **Done as:** an app pack is a built `frontend/dist`, served in place of the bundled one while it is newer than the hub's app; a hub never asks GitHub. The backend still updates with the hub itself (PR-30).

**Gate 3 check:** pre/post gains measured against baseline.

## M4 Scale and beyond

### [ ] PR-30 Hub image build (L, split)

- **Depends on:** PR-01, PR-19, PR-22. **Branch:** `feat/pr-30x-hub-image`
- **Scope:** `packaging/hub/` scripts (pi-gen or Debian live-build) producing a flashable image: systemd service, `hostapd` hotspot, captive portal to `http://arcx.local`, watchdog, read-only root with a data partition. Release workflow builds it.
- **Acceptance:** a fresh Pi 5 flashed with the image serves a lesson to a phone within 3 minutes of power-on, with no keyboard or screen attached.
- **Split (built without a Pi; acceptance waits for one):** **30a** the image: pi-gen stage, arm64 package, `arcx.service` on port 80, PIN from `arcx.txt` on the boot partition, data partition added and encrypted on first start, CI workflow `hub-image.yml` ✅ ([Hub image](HUB_IMAGE.md)) · **30b** hotspot (NetworkManager's shared mode, not a separate `hostapd`) and captive portal: all names lead to the hub, other sites redirect to `http://10.42.0.1/` ✅ · **30c** read-only root (`overlayroot`, boot partition left writable), hardware watchdog and a health check, the clock saved on the data partition, image in the release workflow ✅. PR-30 stays open until the acceptance is checked on a real Pi 5.

### [x] PR-31 Hub health page (S)

- **Depends on:** PR-22, PR-20. **Scope:** version, active packs, storage, uptime, battery if available, last export. **Acceptance:** visible behind the PIN.

### [x] PR-32 Home practice sync (M)

- **Decided:** the phone downloads a batch at school (problems with answers and hints, checked on the phone), practises offline, and replays the answers on school Wi-Fi. **Split:** **32a** backend: `POST /api/lesson/home-batch`, `answered_at` on answers, home problems counted only once answered ✅ · **32b** frontend: **Take practice home** (lesson), **Practise at home** (card screen, works offline), answers through the outbox ✅. **Limit:** the service worker only runs over https or localhost, so the phone opens the app offline only from a hub with `ARCX_HTTPS=1`; on a plain-http hub the tab must stay open between school and home.
- **Depends on:** PR-05, PR-09. **Scope:** a parent's phone installs the PWA from the hub, signs in with `learner_code`, practises offline at home, and replays attempts to the hub when back on school Wi-Fi. Attempts are idempotent by `device_id` + `seq`. **Acceptance:** home attempts appear in class progress without duplicates.

### [x] PR-33 Knowledge estimate (BKT) for item selection (M)

- **Depends on:** PR-06. **Scope:** `services/knowledge.py` with per-skill Bayesian knowledge tracing updated on each first-try answer; used to order practice and schedule review. The mastery rule stays the gate. Parameters live in a content pack. **Acceptance:** with BKT off, behaviour is identical to today; with it on, simulations show fewer problems to mastery for strong learners and more practice for weak ones.
- **Decided:** BKT pauses a known skill until tomorrow when only the second-day part of the mastery rule is missing, and brings reviews forward as the estimate fades (forgetting, 2%/day, chosen by simulation). Default parameters ship with the app; a content pack overrides them. **Result:** problems to mastery about 11 to 4 for strong learners; reviews in 30 days 6.9 to 7.5 for weak learners and unchanged for strong ones. Over 90 days strong learners also get more reviews (6 to 12), because the review gaps stop at about 10 days (see PEDAGOGY.md).

### [x] PR-34 Item difficulty features (S)

- **Depends on:** PR-33. **Scope:** generators tag problems (size, carrying, visual or symbolic); selection steps difficulty within a skill. **Acceptance:** tags covered by tests for every generator.
- **Decided:** tags are worked out from each problem (`services/difficulty.py`), so every generator is covered without each one tagging. Level steps with number size, the one tag that varies within a skill: small after a wrong first try (or none), medium after one or two right in a row, large after three. Placement and the mastery rule are unchanged.

### [ ] PR-35 Spoken number answers (research spike, not merged to product)

- **Depends on:** PR-16. **Scope:** a separate branch evaluating small offline Swahili and English ASR on recorded children's numbers 0-100; report accuracy and latency on a Pi 5. Ship only if accuracy exceeds 95%. **HUMAN DECISION** to proceed.

### [ ] PR-36 Parent SMS (county platform)

- **Depends on:** PR-26. **Scope:** opt-in monthly messages from the county service, never from the hub; consent records; message templates reviewed by teachers. **HUMAN DECISION:** SMS provider and budget.

# 6. Dependency overview

```text
PR-02 ─┬─ PR-01 ─┬─ PR-08
       │         ├─ PR-09 ── PR-32
       │         └─ PR-19 ── PR-30
       ├─ PR-15 ── PR-18
       └─ PR-22 ── PR-29, PR-31
PR-03 ─┬─ PR-04 ── PR-05 ── PR-06 ─┬─ PR-24 ── PR-25 ── PR-26 ── PR-36
       │                           ├─ PR-20
       │                           └─ PR-33 ── PR-34
       ├─ PR-07
       ├─ PR-17 ── PR-18
       ├─ PR-21 ─┬─ PR-22
       │         └─ PR-23
       └─ PR-27
PR-10 ─┬─ PR-11
       ├─ PR-12 ── PR-13, PR-14 ── PR-15
       └─ PR-16 ── PR-35
```

PRs with no unmerged dependencies can run in parallel on separate branches, but merge them one at a time and rebase the others.

# 7. Human decisions needed, in order

| When | Decision | Blocks |
| --- | --- | --- |
| Before PR-09 | Allow a Vite PWA plugin, or hand-write the service worker | PR-09 |
| Before PR-11 | Who reviews Kiswahili strings | PR-11 (showing Kiswahili to children) |
| Before PR-16 | Voice recording budget and voice actors | Full audio coverage |
| Before PR-21 | Who holds the pack-signing private key | PR-21, PR-22 |
| Before PR-25 | DPIA, ODPC registration, county data agreement | PR-25 and anything that sends data |
| Before PR-26 | Where the county store is hosted and who runs it | PR-26 |
| Before PR-27 | SQLCipher or disk encryption | PR-27 |
| Before PR-35, PR-36 | Proceed with speech input; SMS provider and budget | PR-35, PR-36 |

# 8. Quality bars the agent must keep

| Bar | Target |
| --- | --- |
| Correctness | Zero wrong answers marked right (property tests on generators and checkers) |
| Hub capacity | 40 clients on a Pi 5, p95 under 300 ms |
| Durability | No acknowledged answer lost across a power cut |
| Offline | No external URL in the frontend build; no outbound calls except the update check and explicit exports |
| Privacy | No nickname or learner id in any data leaving the hub |
| Accessibility | Every learner action possible without reading; touch targets at least 48 px |
| PR size | About 400 changed lines or fewer |
