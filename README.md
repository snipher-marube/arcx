<img src="docs/assets/logo.png" alt="ARCx: Assisted Reading and Counting" width="420">

# ARC<sub>x</sub> 🇰🇪

*ARC<sub>x</sub> (Assisted Reading & Counting), formerly Tally AI and Math Tutor, is maths for Kenyan Lower Primary, Grades 1–3, that works offline.*

ARC<sub>x</sub> is a product of [Blooming World International (BLWI)](https://blwi.org/en/arcx/).

**An open-source, offline math tutor that helps Kenyan children in Lower Primary (Grades 1–3) *understand* maths, aligned to the Competency Based Education (CBE) curriculum.**

[![CI](https://github.com/snipher-marube/arcx/actions/workflows/ci.yml/badge.svg)](https://github.com/snipher-marube/arcx/actions/workflows/ci.yml)
[![Docs](https://readthedocs.org/projects/arcx/badge/?version=stable)](https://arcx.readthedocs.io/en/stable/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Contributions welcome](https://img.shields.io/badge/contributions-welcome-brightgreen.svg)](CONTRIBUTING.md)

Many Kenyan schools and homes have little or no internet. ARC<sub>x</sub> needs none: it runs on one modest laptop, or on a Raspberry Pi 5, and serves a whole class of tablets and phones over its own Wi-Fi, with no data bundle and no cloud account.

It isn't just a chatbot. A **teaching engine** written in code decides what each child should learn next, gives problems with answers it has worked out itself, spots the specific mistake a child makes, and gives hints instead of answers. A small local AI model (through [Ollama](https://ollama.com)) helps with the language: child-friendly wording, Kenyan stories and encouragement. Read **[how it teaches](docs/PEDAGOGY.md)**.

> **Status: v0.20, ready for a first school pilot.** Children sign in with their card and 3 secret pictures, take a placement check, and learn across Grades 1–3 (numbers, adding and taking away, money, time, shapes, fractions and patterns) with hints, read-aloud, Kenyan word problems, "My path" and home practice on a phone. Teachers get this week's plan, class progress with a mark book, term assessments and reports, Teach the class on a projector, printable worksheets and a station timer. A laptop or a Raspberry Pi 5 serves the whole class; content and updates arrive by USB stick; an optional county service shows class totals, never names. Kiswahili, a real Raspberry Pi test and the pilot itself are next: see [What's new](docs/CHANGELOG.md), the [Roadmap](docs/ROADMAP.md) and the [Build plan](docs/BUILD_PLAN.md).

---

## How it teaches

| Principle | What it means for a child |
| --- | --- |
| 🧭 **Right level, not right grade** | A short placement check finds where they really are, so a Grade 3 child who needs Grade 1 skills starts there |
| 🪜 **Skill by skill, until mastered** | Small steps (count → add within 10 → make 10 → ...). They move on only once a skill is secure |
| 🥭 **Objects, then pictures, then numbers** | 5 mangoes + 3 mangoes, then dots on a ten-frame, then `5 + 3 = 8` |
| 💡 **Hints, not answers** | Nudge, then a picture, then a worked example, then they try again themselves |
| 🔍 **Learning from mistakes** | `7 + 5 = 75` gets help with what "+" means, not just "wrong" |
| 🔊 **Works for early readers** | Read-aloud, pictures and big buttons. Kiswahili planned |

Full details: **[docs/PEDAGOGY.md](docs/PEDAGOGY.md)**.

## Features

- 📴 **Fully offline.** Everything runs on the learner's device.
- 🧒 **Made for ages 6–9.** Simple language, short sessions, familiar Kenyan examples (mangoes, shillings, matatus).
- 📚 **CBE-aligned.** Grades 1–3 Mathematics strands: Numbers, Measurement and Geometry. See [docs/CURRICULUM.md](docs/CURRICULUM.md).
- ✅ **Maths in code.** Correct answers are always calculated in code, never trusted to the AI.
- 🪶 **Lightweight.** The default model is `qwen2.5:1.5b` (about 1 GB), and you can swap in a different one.
- 🏫 **One computer, a whole class.** Tick **Let tablets and phones connect** and the class's tablets and phones use one laptop's tutor, on the school Wi-Fi or the laptop's hotspot. Or flash the **Raspberry Pi 5 hub image**: its own Wi-Fi, encrypted data, and it survives power cuts. Answers given while the Wi-Fi drops are kept and sent later.
- 🔐 **Everyone signs in.** Each child taps their card and 3 secret pictures (no reading or typing). Teachers and whoever runs the hub have their own PINs, and every grown-up screen says whose it is.
- 👩‍🏫 **Tools for teachers.** This week's plan, class progress with a mark book, term assessments with a printable report, Teach the class on a projector, worksheets with answer keys, and a station timer.
- 🏠 **Home practice.** A child takes 15 problems home on a phone and practises offline; the answers reach the teacher at school, counted once.
- 📦 **Updates by USB stick.** Signed content packs bring new stories, recordings, mistake wording and app updates to a hub with no internet.
- 🛡️ **Private by design.** Learners use nicknames, their data stays on the hub, and it is deleted at the end of their school year. The optional county service gets weekly class totals only, encrypted, never a name. See [Child safety](docs/CHILD_SAFETY.md).
- 🔌 **Simple API.** A FastAPI backend that any frontend (web, desktop, kiosk) can call.

## How it works

```
┌──────────────┐   HTTP    ┌──────────────────────────┐   HTTP   ┌──────────────┐
│ Vue frontend │ ────────▶ │ FastAPI backend          │ ───────▶ │ Ollama +     │
│  :5173       │ ◀──────── │  teaching engine (code)  │ ◀─────── │ small model  │
└──────────────┘   JSON    │  + language layer        │          │  :11434      │
                           └──────────────────────────┘          └──────────────┘
                     all on the same machine, no internet needed
```

The browser can be on the same computer or, in hub mode, on a tablet on the same Wi-Fi. Lessons never need the AI: if Ollama is off, only "Ask a question" and the AI-written extras stop. [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) shows the parts in detail.

## Install

**Just want to use it?** No programming needed. First [choose a setup](docs/CHOOSING_A_SETUP.md), then follow its manual:

| Setup | Download | Manual |
| --- | --- | --- |
| One computer, one child at a time | Windows `.exe` or Linux `.deb` | [Install](docs/INSTALL.md) |
| A Linux computer serves the class | Linux `.deb` | [Linux computer as the hub](docs/manuals/linux-hub.md) |
| A Windows laptop serves the class | Windows `.exe` | [A laptop or desktop as the hub](docs/guides/hub-runner.md#a-laptop-or-desktop-as-the-hub) |
| A Raspberry Pi 5 serves the class | `arcx-hub-<version>.img.xz` | [Hub image](docs/HUB_IMAGE.md) |

**Download:** [Windows](https://github.com/snipher-marube/arcx/releases/latest/download/ARCxSetup.exe) · [Linux (.deb)](https://github.com/snipher-marube/arcx/releases/latest/download/arcx_amd64.deb) · [Raspberry Pi 5 image](https://github.com/snipher-marube/arcx/releases/latest/download/arcx-hub.img.xz) (or the [Download page](https://arcx.readthedocs.io/en/stable/DOWNLOAD/), and every version on [GitHub releases](https://github.com/snipher-marube/arcx/releases)). Then each person has a manual for their part: [learners](docs/guides/learners.md), [teachers](docs/guides/teachers.md), [parents](docs/guides/parents.md), [whoever runs the hub](docs/guides/hub-runner.md) and [county staff](docs/guides/county.md).

## Quick start (for developers)

**You need:** [Python 3.14](https://www.python.org/) (uv installs it for you), [uv](https://docs.astral.sh/uv/), [Node.js 20+](https://nodejs.org/), [Ollama](https://ollama.com/download), and `make` (optional, but it makes things easier).

```bash
# 1. Clone
git clone https://github.com/snipher-marube/arcx.git
cd arcx

# 2. Install dependencies and create backend/.env
make setup

# 3. Download the model (one-time, needs internet, ~1 GB)
make model

# 4. Run the tutor (one process)
make start       # http://localhost:8000  ← open this to try a lesson
```

Working on the code? Run the backend and frontend separately, so changes reload as you save:

```bash
make backend     # http://localhost:8000  (API docs at /docs)
make frontend    # http://localhost:5173  ← open this while developing
```

Try a lesson problem (no AI needed):

```bash
curl -X POST http://localhost:8000/api/lesson/problems \
  -H "Content-Type: application/json" \
  -d '{"skill_id": "add-within-20"}'
```

Then answer it, or ask for hints, using the returned `id` (see [docs/API.md](docs/API.md#lesson-api)). Or open http://localhost:8000/docs to try every endpoint in the browser.

Ask the AI a free question:

```bash
curl -X POST http://localhost:8000/api/tutor/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "Wanjiru has 5 mangoes and buys 3 more. How many does she have?"}'
```

No `make`? Platform-specific steps (including Windows) are in **[docs/SETUP.md](docs/SETUP.md)**.

## Common commands

| Command         | What it does                         |
| --------------- | ------------------------------------ |
| `make setup`    | Install all dependencies             |
| `make model`    | Pull the default Ollama model        |
| `make start`    | Build the app and run it as one process on :8000 |
| `make backend`  | Run the API with auto-reload         |
| `make frontend` | Run the web app                      |
| `make test`     | Run backend and frontend tests (no model needed) |
| `make lint`     | Check code style                     |
| `make format`   | Auto-format code                     |
| `make skills`   | Check the skill map files            |
| `make problems` | Print sample problems for each skill |
| `make build`    | Production build of the frontend     |
| `make loadtest` | 40 simulated learners against a test hub |
| `make eval`     | Score the AI model on the evaluation set (needs Ollama) |
| `make docs`     | Preview the documentation site       |

## Project structure

```
arcx/
├── backend/                 FastAPI app (Python, managed with uv)
│   ├── main.py              App entry point, CORS, health routes
│   ├── config.py            Settings (env vars / .env)
│   ├── launcher.py          Desktop entry point for the installed app
│   ├── routers/             /api endpoints: lesson, learners, placement, classes, assessments,
│   │                        overview, hub, packs, exports, usage, updates, tutor
│   ├── services/            Teaching engine, database and migrations, Ollama client, checks
│   ├── skills/              Skill map: one YAML file per CBE sub-strand
│   ├── locales/en.json      Words a child reads that the backend writes
│   ├── prompts/             The AI model's instructions (plain text)
│   ├── eval/                Evaluation set for the AI model
│   ├── data/                Local learner database (created on first run, never committed)
│   └── tests/               Pytest tests (Ollama is mocked)
├── frontend/                Vue 3 + Vite web app: learner screens and the grown-ups' screens
├── county/                  County service: imports hub exports, dashboards per school
├── packaging/               Windows and Linux installers; hub/ is the Raspberry Pi 5 image
├── scripts/                 Load test and power-cut test
├── docs/                    Contributor and project documentation
└── .github/                 CI, issue and PR templates
```

## Documentation

The guides in `docs/` are also published as a website: **https://arcx.readthedocs.io/en/stable/** for the latest release, or [`latest`](https://arcx.readthedocs.io/en/latest/) for what is on `main` (preview it locally with `make docs`).

| Doc | For |
| --- | --- |
| [docs/WHO_USES_WHAT.md](docs/WHO_USES_WHAT.md) | **Which part is yours:** learners, teachers, parents, whoever runs the hub, county staff and developers, each with a step-by-step manual |
| [docs/manuals/linux-hub.md](docs/manuals/linux-hub.md) | Setting up a Linux computer as a school's hub, from the `.deb`, and running it day to day |
| [docs/PEDAGOGY.md](docs/PEDAGOGY.md) | **Start here.** How the tutor teaches, and why, plus an FAQ |
| [CONTRIBUTING.md](CONTRIBUTING.md) | How to contribute: workflow, branches, commits, PRs |
| [docs/CHOOSING_A_SETUP.md](docs/CHOOSING_A_SETUP.md) | One computer, a laptop serving the class, or a Raspberry Pi 5 hub: which fits your school |
| [docs/INSTALL.md](docs/INSTALL.md) | Install the tutor on Windows or Linux (for parents, teachers and schools) |
| [docs/HUB_IMAGE.md](docs/HUB_IMAGE.md) | Raspberry Pi 5 hub image: flashing, settings, first start |
| [docs/CHANGELOG.md](docs/CHANGELOG.md) | What's new in each release, and what to do before updating |
| [docs/SETUP.md](docs/SETUP.md) | Detailed dev setup on Linux, macOS and Windows, plus troubleshooting |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Current system, target design, and design principles |
| [docs/API.md](docs/API.md) | Backend endpoints and configuration |
| [docs/PACKS.md](docs/PACKS.md) | Content packs: stories, recordings and app updates by USB, signed |
| [docs/CURRICULUM.md](docs/CURRICULUM.md) | CBE Grades 1–3 Mathematics scope and skill progression |
| [docs/SKILLS.md](docs/SKILLS.md) | How to read, add and check skills (for teachers, no coding needed) |
| [docs/CHILD_SAFETY.md](docs/CHILD_SAFETY.md) | Rules for content, prompts and learner data |
| [docs/ROADMAP.md](docs/ROADMAP.md) | What's planned, plus good first issues |
| [docs/BUILD_PLAN.md](docs/BUILD_PLAN.md) | Step-by-step plan for school hubs and pilots, one pull request at a time |
| [docs/RELEASING.md](docs/RELEASING.md) | How maintainers build the installers and publish a release |
| [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) | Community standards |
| [SECURITY.md](SECURITY.md) | Reporting vulnerabilities |

## Contributing

You don't have to write code to help. We need:

- 👩‍🏫 **Teachers and parents** to break topics into skills, list common mistakes children make, and review explanations.
- 🐍 **Python developers** for the teaching engine, prompts and evaluation.
- 🎨 **Frontend developers and designers** for a child-friendly UI.
- 🌍 **Translators** for Kiswahili support.

Read the full docs at https://arcx.readthedocs.io/en/latest/ and [CONTRIBUTING.md](CONTRIBUTING.md), then pick an issue labelled [`good first issue`](https://github.com/snipher-marube/arcx/labels/good%20first%20issue).

## License

[MIT](LICENSE) © ARC<sub>x</sub> contributors.

*This project is community-built and is not affiliated with or endorsed by the Kenya Institute of Curriculum Development (KICD) or the Ministry of Education.*
