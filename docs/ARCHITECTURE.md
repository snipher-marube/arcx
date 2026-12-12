# Architecture

This page describes the system **as it is today** and the **target design** we're building toward. The reasons behind the target design are in [PEDAGOGY.md](PEDAGOGY.md).

## Target design

A teaching engine written in code drives learning. The small AI model is a helper for language only.

```
 Learner's device (laptop / mini PC). No internet required at runtime.
┌─────────────────────────────────────────────────────────────────────────┐
│                                                                         │
│  ┌───────────────────┐        ┌──────────────────────────────────────┐  │
│  │ Vue frontend      │  HTTP  │ FastAPI backend                      │  │
│  │ • lesson screen   │ ─────▶ │                                      │  │
│  │ • visual tools    │ ◀───── │  Lesson engine                       │  │
│  │ • read-aloud      │        │   ├─ skill map (data files)          │  │
│  │ • ask a question  │        │   ├─ problem generator   (code)      │  │
│  └───────────────────┘        │   ├─ answer checker +                │  │
│                               │   │  misconception rules (code)      │  │
│                               │   ├─ hint ladder                     │  │
│                               │   └─ mastery + review    (code)      │  │
│                               │                                      │  │
│                               │  Learner progress ── SQLite (local)  │  │
│                               │                                      │  │
│                               │  Language layer ──▶ Ollama + small   │  │
│                               │  (wording, stories,     model        │  │
│                               │   free questions)                    │  │
│                               └──────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────┘
```

### Components

| Component | Responsibility | Status |
| --- | --- | --- |
| Skill map | Ordered skills per CBE sub-strand, with prerequisites, stored as data files teachers can review | Built: `skills/*.yaml`, `services/skill_map.py` ([SKILLS.md](SKILLS.md)) |
| Problem generator | Creates problems for a skill. The correct answer is computed in code | Built: `services/problems.py` |
| Answer checker | Marks answers and recognises common misconceptions | Built: `services/answer_checker.py` (rules); wording in `misconceptions/*.yaml` |
| Hint ladder | Nudge, then picture, then worked example, then a new try | Built: `services/hints.py` |
| Learner progress | Mastery per skill and review schedule, stored locally in SQLite | Built: `services/db.py`, `services/learners.py`, `services/mastery.py`, `services/review.py` |
| Lesson API | Next problem, submit answer, get hint | Built: `routers/lesson.py` ([API.md](API.md#lesson-api)) |
| Language layer | The AI model writes word problems, re-explains, and encourages. It never decides correctness | Partly built: `services/ollama_client.py`, `services/word_problems.py`, `services/background_writer.py`, `services/feedback_lines.py` (word problems and varied feedback in lessons) |
| Free-question mode | `POST /api/tutor/ask`: a secondary "ask a question" mode | Built |

See [ROADMAP.md](ROADMAP.md) for the order of work.

## Current system

The backend has two modes: the **lesson API** (the teaching engine, no AI) and the **free-question mode** (AI). The frontend has the learner screens (picker, placement check, lesson, My path, Ask a question) and the grown-ups' screens (class progress, Teach the class, worksheets, station timer). In hub mode, tablets on the same Wi-Fi open the same app from one computer.

```
┌──────────────┐  /api/lesson/*        ┌──────────────────────────────┐
│ Vue 3 + Vite │ ───────────────────▶  │ FastAPI (backend/)           │
│ frontend/    │ ◀───────────────────  │  routers/lesson.py           │──▶ skill map, problems,
│ :5173        │                       │                              │    answer checker, hints
│              │  /api/tutor/ask       │  routers/tutor.py            │──▶ Ollama :11434
│              │ ───────────────────▶  │                              │    (qwen2.5:1.5b)
└──────────────┘                       └──────────────────────────────┘
```

### Backend files

| File | Responsibility |
| --- | --- |
| `main.py` | Creates the FastAPI app, configures CORS, registers routers, serves `/health`, and serves the built web app at `/` |
| `frontend.py` | Serves `frontend/dist` after the API routes, so the tutor runs as one process (`make start`) |
| `launcher.py` | Desktop entry point for the installed app: keeps learner data in the user's data folder, starts the server on 127.0.0.1 (or the network in hub mode, `ARCX_HOST=0.0.0.0`, only with a grown-ups PIN) and opens the browser. A second launch only opens the browser again. Downloads the AI model in the background if Ollama doesn't have it yet |
| `config.py` | `Settings` class (pydantic-settings). Reads env vars and `.env` |
| `routers/lesson.py` | HTTP layer for the teaching engine: `/api/lesson/*` (skills, problems, answers, hints) |
| `routers/learners.py` | HTTP layer for learners: `/api/learners/*` (create, list, progress, next skill, reviews, reset, delete) |
| `routers/overview.py` | HTTP layer for the class overview: `/api/overview`, every learner's progress, recurring mistakes and suggested groups for teachers and parents |
| `routers/placement.py` | HTTP layer for the placement check: start, answer, latest result |
| `routers/classes.py` | HTTP layer for classes: `/api/classes` (list open; add, rename and delete behind the grown-ups PIN) |
| `routers/updates.py` | HTTP layer for updates: `/api/update` (is a newer version out) and `/api/update/install` (Windows) |
| `routers/hub.py` | HTTP layer for the hub: `/api/hub` (is a PIN set), `/api/hub/unlock` (PIN for a token), `/api/hub/ai` (is the AI helper on) and `/api/hub/health` (🔒 version, packs, storage, uptime, battery, last export). `require_grown_up` in `dependencies.py` guards the teacher and destructive endpoints |
| `dependencies.py` | Shared FastAPI dependencies (database, stores). Tests swap in a temporary database |
| `routers/tutor.py` | HTTP layer for free questions: request validation, response models, and `/api/tutor/*` |
| `services/ollama_client.py` | Calls the local model through Ollama with the system prompt, with timeout and error handling |
| `services/messages.py`, `locales/en.json` | The words a child reads that code writes (problem questions, day and shape names, hints and worked examples, fixed feedback, next-skill reasons): `msg("problem.number-after", n=15)`. Same format as the web app's `frontend/src/locales/en.json`. A test fails on a key missing from `en.json` |
| `services/prompts.py` | Loads prompt files from `prompts/`: drops `#` note lines, fills `{grade}`, and rejects unknown placeholders |
| `prompts/tutor_system.txt` | The tutor's instructions to the model. Plain text that teachers can edit |
| `services/word_problems.py` | Asks the model for a short Kenyan story around a generated sum, then checks it in code: exactly the sum's numbers as digits, no answer given, one question at the end, short, a take-away word for take-away sums, the name code picked with the right pronouns, nothing personal. Failed stories are thrown away |
| `prompts/word_problem.txt` | The model's instructions for writing a word problem |
| `services/background_writer.py` | Background task started with the app. Takes turns between two jobs: a story for the skill with the fewest (up to `STORY_TARGET_PER_SKILL`) and a feedback line for the situation with the fewest (up to `FEEDBACK_TARGET_PER_SITUATION`). Rests when both are full, or after 10 rounds in a row save nothing new. Waits and retries when Ollama isn't running. `python -m services.background_writer` shows the counts |
| `services/feedback_lines.py` | Asks the model for one short feedback line for a situation, with an effort or strategy to praise picked by code, then checks it: short, no numbers, no questions, no ability or speed praise, nothing shaming or personal; praise never sounds like "not yet", and "not yet" never sounds like the answer is right |
| `services/feedback_store.py` | Saved feedback lines in the `feedback_lines` table, without repeats. Re-checks each line when handing it out and deletes any that fail newer checks; falls back to the fixed lines |
| `prompts/feedback_line.txt` | The model's instructions for writing a feedback line |
| `services/story_store.py` | Saved stories in the `stories` table, each with the sum and answer it was written from. Hands out the least-used story first |
| `eval/cases.yaml`, `eval/run.py` | The evaluation set: word problems with their sums, and sums the model answers, Grades 1–3. `make eval` asks the model about each (plus stories and feedback lines) and reports how often its replies pass the app's checks, and how long they take |
| `services/math_verifier.py` | Works out the answer to simple arithmetic questions in code and checks the model's answer |
| `services/skill_map.py` | Loads and checks the skill map in `skills/*.yaml` |
| `services/problems.py` | One problem generator per skill. Answers are computed in code |
| `services/answer_checker.py` | Marks an answer and names the likely mistake, with child feedback and a hint step |
| `services/hints.py` | Builds the hint ladder for a problem: nudge, picture (a visual for the frontend) and worked example |
| `services/explanations.py` | "Explain it another way": the same adding or take-away problem taught with a second method, different from the first hint (count on, count up, jump in tens then ones). Written in code; only the problem's own numbers, never a result |
| `services/db.py` | The local SQLite database: one file, created on first start. WAL mode with `synchronous = FULL`: an answer is on disk before it's acknowledged, so a crash or power cut never loses it (`scripts/power_pull_test.py` checks this). Tables: `schools`, `classes`, `learners`, `problems`, `attempts`, `placements`, `placement_problems`, `stories`, `feedback_lines` |
| `services/migrations/` | Schema changes, in order. `baseline.py` is the schema at version 6 (v0.18.0); each later change is a numbered file (`v0007_*.py` onward), listed in `STEPS`. At start, pending ones run in one transaction (all or nothing), after copying the database to `<file>.bak-<old version>` |
| `frontend/public/sw.js` | The offline app: a hand-written service worker that keeps the page and built files on the device (never `/api`). Lesson answers that can't reach the hub wait in `src/lib/outbox.js` |
| `packaging/hub/` | For the hub image (PR-30): `arcx-data-open` and `arcx-data.service` unlock and mount the LUKS2-encrypted data partition at boot, encrypting a plain one in place first; `arcx-data-key` derives its key from the Pi 5 OTP secret. `test-data-crypt.sh` checks it on a loop-file disk (root, CI) |
| `services/problem_store.py` | Saves problems handed out and every answer, so answers are checked on the server. Answers (`attempts`) are append-only and carry `device_id`, `session_id` and `seq`; a repeated `device_id` + `seq` is saved once. `attempts.misconception` is the checker's misconception id |
| `services/learners.py` | Learners (nickname and avatar only, plus a random `public_id` UUID, 6-character `learner_code` and their `language`) and per-skill progress, with reset and delete. Nicknames are unique per class |
| `services/mastery.py` | The mastery rule and choosing a learner's next skill |
| `services/review.py` | Spaced review: when each mastered skill should come back |
| `services/difficulty.py` | Tags each problem's difficulty within its skill (number size, regrouping, picture, symbols or words) and picks the next practice problem at the level the learner's latest first tries earned |
| `services/knowledge.py` | Knowledge estimate (BKT with daily forgetting), off unless `ARCX_KNOWLEDGE`: pauses a known skill that can't be mastered until tomorrow, and brings reviews forward as the estimate fades. Parameters from the content pack's `knowledge/params.yaml` |
| `services/placement.py` | The adaptive placement check: which skill to ask next, and when to stop |
| `services/placement_store.py` | Saves placement checks and their results |
| `services/usage.py` | Practice sessions and minutes from answer times, per class per week (`/api/usage`), for the head teacher; also the term report's minutes |
| `services/aggregates.py` | Class summaries per finished week for the county, in the `outbox` table: no learner names or ids, nothing counting fewer than 5 learners. `python -m services.aggregates` writes and prints them |
| `services/retention.py` | End-of-year deletion: on 1 January, deletes the learners of classes whose school year (`classes.year`) has ended, after their county summaries are exported when export is on. Runs at start and every 6 hours (`main.py`); `python -m services.retention` by hand. Off with `ARCX_RETENTION=false` |
| `services/exports.py` | Exports the outbox for the county as one file, encrypted to the county's key and signed by the hub's (`/api/exports`, School usage screen): to a USB stick or `COUNTY_URL`. Off unless `ARCX_EXPORT` and the county key are set. `python -m tools.export` is the county's side (`keygen`, `read`) |
| `county/` | The county service, separate from the hub (its own `pyproject.toml`, SQLite): registers hubs' keys, imports their exports from USB (`python -m county import`) or `POST /api/imports`, de-duplicated. See `county/README.md` |
| `services/term_report.py` | The term report's numbers (`/api/classes/{id}/report`): minutes practised from answer times, and the pre/post change per subtask |
| `services/weekly_plan.py` | This week's plan for a class (`/api/classes/{id}/plan`): up to 3 groups from the class overview, each with its main mistake, a sentence and activities, all from code and the catalogues |
| `services/classes.py` | Classes in the hub's one school (`schools`, `classes` tables). Learners belong to a class (`learners.class_id`); a class with learners, or the last class, can't be deleted |
| `services/hub_health.py` | What the Hub health screen shows: storage of the data folder, battery (Linux `/sys/class/power_supply`), app start time, last county export |
| `services/hub_pin.py` | The grown-ups PIN roles (teacher, hub): signed short-lived tokens (HMAC, standard library) and a per-device lockout after wrong PINs |
| `services/pins.py` | Where the PINs come from: settings, or chosen in the app on first start (hashed, PBKDF2) |
| `services/packs.py` | Packs on the hub (`/api/packs`): import from an upload or USB stick, unpack to a versioned folder, switch atomically, roll back; skills come from the active content pack (`get_skill_map`), and the web app from the active app pack while it is newer (`frontend.py`) |
| `services/pack_format.py` | The `.arcxpack` format ([PACKS.md](PACKS.md)): build, sign and verify packs (Ed25519 via PyNaCl, SHA-256 per file); `python -m tools.pack` is its command line. `python -m tools.studio` writes a content pack's stories and feedback lines with Ollama |
| `services/hub_cert.py` | HTTPS on the hub (`ARCX_HTTPS=1`): a CA made once and a hub certificate for its current addresses, both with the `openssl` program |
| `skills/` | Skill map data files, one per CBE sub-strand ([SKILLS.md](SKILLS.md)) |
| `tests/` | Pytest suite. The model is always faked |

**Rule of thumb:** routers don't talk to Ollama directly, and services don't know about HTTP. This keeps the model swappable and the logic testable. The lesson engine follows the same rule.

### Request flow (free-question mode)

1. The frontend sends `POST /api/tutor/ask` with `{"question": "...", "grade": 2}`.
2. `routers/tutor.py` validates the body and calls `generate_tutor_response()`.
3. The service loads the system prompt from `prompts/tutor_system.txt` for the learner's grade and awaits `AsyncClient.chat()` on Ollama, so other requests keep being served while the model thinks.
4. `math_verifier.verify()` checks the model's final answer against a calculation in code.
5. The response contains the explanation plus the verification result.

## Design principles

1. **Teach, don't just answer.** Features should help a child understand. See [PEDAGOGY.md](PEDAGOGY.md).
2. **Maths in code, language in the model.** Correct answers, mistake detection and mastery are computed in code. The AI model only handles wording.
3. **Offline first.** No runtime dependency on the internet: no CDNs, cloud APIs or telemetry.
4. **Small and cheap.** Target 4–8 GB RAM CPU-only machines. Prefer models of 2B parameters or fewer.
5. **Child safe by default.** See [CHILD_SAFETY.md](CHILD_SAFETY.md). No accounts with personal details (a nickname and 3 secret pictures), and no personal data leaves the device.
6. **Swappable parts.** The model name, URL, timeout and default grade are settings, not hard-coded values.

## Known limitations

- Everything is in English: Kiswahili is planned. Read-aloud needs an English voice installed on the device.
- Word problems in "Ask a question" are checked only when they have two numbers and clear adding or take-away words. Others (three numbers, sharing, "gave") get the not-sure reply.
- Free questions have no conversation memory. Each question stands alone.
- The background story writer and free questions share one model. While a story is being written, a free question waits for it to finish (a few seconds on CPU, longer on a slow machine).
- Free questions are only roughly kept on maths. A question with no numbers gets a fixed reply in code and never reaches the model, but a question with a number can still be off topic ("I am 7, what is your name?"). Those rely on the prompt, which small models don't follow reliably. Number words are checked in English only.

These are tracked in [ROADMAP.md](ROADMAP.md).
