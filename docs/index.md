<img src="assets/logo.png" alt="ARCx: Assisted Reading and Counting" width="420">

# ARC<sub>x</sub> 🇰🇪

*ARC<sub>x</sub> (Assisted Reading & Counting), formerly Tally AI and Math Tutor, is maths for Kenyan Lower Primary, Grades 1–3, that works offline.*

ARC<sub>x</sub> is a product of [Blooming World International (BLWI)](https://blwi.org/en/arcx/).

**An open-source, offline maths tutor that helps Kenyan children in Lower Primary (Grades 1–3) *understand* maths, aligned to the Competency Based Education (CBE) curriculum.**

Many Kenyan schools and homes have little or no internet. ARC<sub>x</sub> runs entirely **on the learner's device**, a modest laptop with no data bundle and no cloud account.

It isn't just a chatbot. A **teaching engine** written in code decides what each child should learn next, gives problems with answers it has worked out itself, spots the specific mistake a child makes, and gives hints instead of answers. A small local AI model (through [Ollama](https://ollama.com)) helps with the language: child-friendly wording, Kenyan stories and encouragement.

[Download for Windows](https://github.com/snipher-marube/arcx/releases/latest/download/ARCxSetup.exe){ .md-button .md-button--primary }
[Download for Linux](https://github.com/snipher-marube/arcx/releases/latest/download/arcx_amd64.deb){ .md-button .md-button--primary }
[Raspberry Pi 5 and more](DOWNLOAD.md){ .md-button }

## Where to start

Each kind of user has a short guide: **[Who uses what](WHO_USES_WHAT.md)**.

| You are... | Read |
| --- | --- |
| A learner | [Learners](guides/learners.md) |
| A teacher | [Teachers](guides/teachers.md), then [Pedagogy](PEDAGOGY.md) |
| A parent at home | [Parents](guides/parents.md), then [Install](INSTALL.md) |
| Running a school's hub | [Running a hub](guides/hub-runner.md) |
| County staff | [County staff](guides/county.md) |
| A school deciding how to run it (one computer, a laptop or a Raspberry Pi serving the class) | [Choosing a setup](CHOOSING_A_SETUP.md) |
| A parent, teacher or school that wants to use the tutor | [Install](INSTALL.md) |
| Updating from an earlier version | [What's new](CHANGELOG.md): read "Before you update" first |
| Curious how it teaches | [Pedagogy](PEDAGOGY.md), then [Curriculum](CURRICULUM.md) |
| A teacher who wants to add or fix skills (no coding needed) | [Skills](SKILLS.md) |
| A developer | [Setup](SETUP.md), [Architecture](ARCHITECTURE.md) and [API](API.md) |
| A maintainer making a release | [Releasing](RELEASING.md) |

## How it teaches

| Principle | What it means for a child |
| --- | --- |
| 🧭 **Right level, not right grade** | A short placement check finds where they really are, so a Grade 3 child who needs Grade 1 skills starts there |
| 🪜 **Skill by skill, until mastered** | Small steps (count → add within 10 → make 10 → ...). They move on only once a skill is secure |
| 🥭 **Objects, then pictures, then numbers** | 5 mangoes + 3 mangoes, then dots on a ten-frame, then `5 + 3 = 8` |
| 💡 **Hints, not answers** | Nudge, then a picture, then a worked example, then they try again themselves |
| 🔍 **Learning from mistakes** | `7 + 5 = 75` gets help with what "+" means, not just "wrong" |
| 🔊 **Works for early readers** | Read-aloud, pictures and big buttons. Kiswahili planned |

## Get involved

You don't have to write code to help: teachers, parents, designers and translators are all needed. Start with the [contributing guide](https://github.com/snipher-marube/arcx/blob/main/CONTRIBUTING.md) and the [Roadmap](ROADMAP.md).

*This project is community-built and is not affiliated with or endorsed by the Kenya Institute of Curriculum Development (KICD) or the Ministry of Education.*
