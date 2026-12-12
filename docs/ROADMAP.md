# Roadmap

This is a living plan. Each item should become a GitHub issue. The step-by-step plan for scaling to school hubs and county pilots, split into small pull requests, is in [BUILD_PLAN.md](BUILD_PLAN.md). Items marked 🟢 are good first issues.

The plan follows [PEDAGOGY.md](PEDAGOGY.md): a **teaching engine** (written in code) drives learning, and the **AI model** helps with language. The free-question chat that exists today stays as a secondary "ask a question" mode.

## v0.2: Foundations
- [x] Project setup, contributor docs and CI
- [x] Free-question endpoint (`POST /api/tutor/ask`) with answer verification in code
- [x] 🟢 Backend: return a friendly `503` when Ollama is unreachable, instead of a 500
- [x] 🟢 Backend: use `ollama.AsyncClient` so requests don't block the event loop
- [x] 🟢 Backend: configurable `OLLAMA_TIMEOUT` that returns a friendly `504`
- [x] 🟢 Validate input: limit question length and reject empty strings
- [x] Document the teaching approach ([PEDAGOGY.md](PEDAGOGY.md)) and widen scope to Grades 1–3
- [x] Move the system prompt into its own file (`backend/prompts/tutor_system.txt`) so non-developers can edit it
- [x] Keep free questions on maths in code: questions with no numbers get a friendly redirect without calling the model, and replies are kept short

## v0.3: Teaching engine (no AI needed)
- [x] Skill map format (data files) with prerequisites, plus the first skills: Grade 1–2 addition ([SKILLS.md](SKILLS.md))
- [x] Problem generator per skill. Every problem has a correct answer computed in code
- [x] Answer checker with misconception detection for addition (see the table in [PEDAGOGY.md](PEDAGOGY.md#5-learn-from-wrong-answers-misconceptions))
- [x] Hint ladder per problem kind: nudge, picture, worked example
- [x] Lesson API: new problem, check answer, get hints ([API.md](API.md#lesson-api))
- [x] Learners and progress stored locally (SQLite), with view, reset and delete
- [x] Mastery rules, and choosing each learner's next skill
- [x] Placement check to find each learner's starting level
- [x] Spaced review of mastered skills
- [x] Subtraction skills (Grades 1–2), misconceptions, hints and take-away pictures
- [ ] 🟢 Add skills for other sub-strands (money, time, shapes, ...)
  - [x] Money: count Kenyan coins (Grade 1)
  - [x] Money: coins and notes to KSh 100 (Grade 2)
  - [x] Money: buying and giving change (Grade 3)
  - [x] Time: tell the time to the hour and half hour, with a clock face (Grade 2)
  - [x] Time: quarter past and quarter to (Grade 3)
  - [x] Time: how many hours from one time to another (Grade 3)
  - [x] Time: days of the week (Grade 1), answered by tapping a word
  - [x] Shapes: name circles, triangles, squares and rectangles, turned any way (Grade 1)
  - [x] Shapes: count sides and corners, with pentagons and hexagons (Grade 2)
  - [x] Shapes: name a shape from its sides and corners, in a riddle (Grade 3)
  - [x] Fractions: half of a number, by sharing into 2 equal groups (Grade 2)
  - [x] Lines: count the straight or the curved lines in a picture (Grade 2)
  - [x] Number patterns: find the missing number, counting up in 2s, 5s, 10s (Grade 2)
  - [x] Number patterns: up or down in 2s to 100s, to 1000 (Grade 3)
  - [x] Fractions: halves, quarters or not equal parts of a cut shape (Grade 2), answered by tapping
  - [x] Fractions: a half or a quarter of a number to 40; a quarter is half of a half (Grade 3)

## v0.4: Child-friendly app
- [x] Replace the Vite starter page with the lesson screen: one problem, big number buttons, instant feedback
- [x] Visual tools: counters, ten-frames, number line, base-ten blocks
- [x] Friendly emoji to count (mangoes, goats, balls...), tapped one by one to count them
- [x] Visual tools: Kenyan coins
- [ ] Visual tools: moving counters (not just tapping)
- [x] Hint ladder in the UI
- [x] Frontend test setup (Vitest), with tests for read-aloud text and focus handling
- [x] Component tests (Vue Test Utils, happy-dom) for the number pad, visuals, lesson, placement and learner screens
- [x] Read-aloud with on-device text-to-speech (question, feedback and hints)
- [ ] Read-aloud in Kiswahili
- [x] "My path": every skill as a stepping stone by grade, a star for each one learned, and the learner's animal on the skill they're learning now
- [x] A moment to celebrate when a skill is learned: a star, read aloud, with "Keep going" and "See my path"
- [x] "Ask a question" screen (❓ in a lesson): sums explained in code, instantly; the model only for other questions, and only answers code has checked are shown

## v0.5: AI language layer and reach
- [x] AI writes Kenyan word problems from generated sums. Code checks the numbers
  - [x] Story writer and checks in code (`services/word_problems.py`), tried with `python -m services.word_problems`
  - [x] Write stories ahead of time in the background and save them, because the model is too slow to wait for in a lesson
  - [x] Show saved stories in lessons, read aloud
- [x] "Explain it another way": a second method for a stuck child, written in code. Tried with the AI first: on `qwen2.5:1.5b` it nearly always worked out the answer, and some explanations had wrong maths
- [x] Varied, warm feedback: AI-written lines for praise and "not yet", checked in code
- [ ] Kiswahili prompts, audio and UI
- [x] Teacher and parent view: progress per skill, suggested groups, mistakes each learner keeps making ("See class progress" in the teachers' and parents' section). Each group opens Teach the class or a worksheet on its skill, and learners who keep making the same mistake are grouped too. Downloads as a spreadsheet (CSV)
- [x] Teach the class: one screen (laptop, projector or TV) for the whole class. The teacher picks a skill; big problems with their pictures, "Show how" (the hint ladder), "Show the answer", "Go back a step", and the mistakes to watch for. Nothing about children is saved
- [x] Teach the class: after the answer, the teacher taps "Most / Some / Few got it" and ARC<sub>x</sub> suggests what to do next (move on, go through it together, or go back a step). Nothing is saved
- [x] Printable worksheets per skill (Worksheet in Teach the class): 10 problems with their pictures, then an answer key whose wrong answers point to a lettered list of what each mistake means and what helps
- [x] Station timer: a big countdown per group's turn for station rotation on one device, calling the next group aloud
- [x] Evaluation set: 100+ cases with answers across Grades 1–3 for each job the model does: word problems to sums, and sums code doesn't explain (`backend/eval/cases.yaml`). Money, time and shapes are worked out in code, so the model is never asked about them
- [x] Script to run the eval set against a model and report how often its replies pass the app's checks, with stories and feedback lines too (`make eval`)
- [x] "Ask a question" mode: AI turns word problems into a sum, code checks it against the story, then calculates and explains
- [x] Compare small models (qwen2.5 0.5b/1.5b, llama3.2:1b, gemma3:1b) and document the results: [qwen2.5:1.5b stays the default](MODELS.md)
- [ ] Fine-tune a small model on teacher-reviewed explanations (only after the evaluation set exists, and never on learner data). See the [FAQ](PEDAGOGY.md#will-the-model-be-fine-tuned-on-what-children-type)

## School hubs (see [BUILD_PLAN.md](BUILD_PLAN.md))
- [x] Hub mode: tablets and phones on the school Wi-Fi use one computer, behind a grown-ups PIN
- [x] Schools and classes, with learners per class and a class picker
- [x] Every answer kept through crashes and power cuts; answers given while the Wi-Fi drops are sent later, counted once
- [x] Load test: one laptop serves 40 learners with replies in 10 ms (95th percentile)
- [x] Every word the app shows or says in one file per language (`locales/en.json`), and a language per learner
- [x] Restyled screens: big and warm for children, a dense frame with a mark book for grown-ups, and no scrolling on a laptop
- [x] AI helper status for teachers, with how to turn it on
- [x] Sign-in: each child with their card and 3 secret pictures; separate teacher and hub PINs; every grown-up screen says whose it is
- [x] Term assessments and a printable term report; this week's plan for a class
- [x] Read-aloud recordings, with the computer's voice as a fallback
- [x] Content packs by USB stick: stories, feedback lines, mistake wording, recordings and app updates, signed ([PACKS.md](PACKS.md))
- [x] County service: hubs export weekly class summaries (no names, encrypted), county dashboards with low-use alerts
- [x] Learners deleted at the end of their class's school year, unless a teacher keeps the class
- [x] Home practice: 15 problems on a phone, practised offline, answers sent back at school
- [x] A laptop as the hub, switched on in the app ([Choosing a setup](CHOOSING_A_SETUP.md))
- [x] Raspberry Pi 5 hub image: own Wi-Fi, sign-in page, encrypted data, survives power cuts ([HUB_IMAGE.md](HUB_IMAGE.md)); still to test on a real Pi
- [ ] Kiswahili catalogue, reviewed by a teacher before children see it
- [x] Misconception wording as data teachers can edit

## v1.0: Deployable and proven
- [x] One-command install: Windows and Linux installers ([INSTALL.md](INSTALL.md))
- [ ] Run on low-cost hardware (Raspberry Pi 5 / old laptops) and document the performance. Started: memory use and speed with fewer CPU threads are in [Older computers](INSTALL.md#older-computers), and the [Pi 5 hub image](HUB_IMAGE.md) is built; a real old laptop and a real Raspberry Pi are still to test, with "Measure this computer" (`arcx --benchmark`) in the app
- [x] Serve the built frontend from FastAPI, so there's only one process to run (`make start`)
- [ ] Field testing in real Grade 1–3 classrooms, with pre- and post-checks per skill

Have an idea? Open a [feature request](https://github.com/snipher-marube/arcx/issues/new/choose).
