# How ARC<sub>x</sub> teaches

> **Read this before building any feature.** It explains *why* the project is built the way it is. If a feature doesn't help a child understand maths better, it doesn't belong here.

## The goal

Help Kenyan learners in **Lower Primary (Grades 1–3)**, aged about 6–9, **understand** maths, not just get answers. A child should leave each session able to do something they couldn't do before, and know *why* it works.

## Why not just a chatbot?

A chatbot that answers questions *feels* helpful, but it doesn't reliably teach young children:

- **Getting an answer is not learning.** Children aged 6–9 learn by doing: handling objects, trying, getting quick feedback, and practising until it sticks. Reading a finished explanation does very little.
- **Small offline models are unreliable teachers.** A ~1.5B model makes arithmetic mistakes, drifts off the curriculum, and has no memory of what a particular child struggles with.
- **Many young learners can't read well yet.** A text chat box shuts out exactly the children who need the most help.

So ARC<sub>x</sub> is built around a **teaching engine**, and the AI model is one helper inside it.

## The core design: the engine teaches, the AI helps with language

```
 Skill map (written and reviewed by teachers, per CBE sub-strand)
        │
        ▼
 Lesson engine ── decides WHAT to teach next and HOW
   • placement check   • mastery tracking   • review of old skills
        │
        ├─▶ Problem generator (code)  → every problem has a known correct answer
        ├─▶ Answer checker (code)     → spots WHICH mistake was made, not just right or wrong
        ├─▶ Hint ladder               → nudge, then picture, then worked example
        └─▶ Small AI model (language) → child-friendly wording, Kenyan stories, encouragement
        │
        ▼
 Child's screen: tappable objects, big buttons, read-aloud audio, praise
```

| Job | Done by | Why |
| --- | --- | --- |
| Choosing the next skill and problem | Lesson engine (code) | Must follow the curriculum and the child's progress |
| Working out the correct answer | Code | Must always be right |
| Recognising the child's mistake | Code (misconception rules) | Must be consistent and testable |
| Deciding when a skill is mastered | Code (mastery rules) | Must be predictable and explainable to teachers |
| Wording, stories, encouragement, re-explaining | AI model | Language is what the model is good at |

**Rule:** the AI model never decides whether an answer is correct, and never invents the numbers in a problem without code checking them.

## Teaching principles

### 1. Skill map and mastery
Each CBE sub-strand is broken into **small skills**, each with prerequisites. For example, for addition:

```
count to 20 → add within 10 → make 10 → add within 20 → add tens → add tens and ones → add with regrouping
```

A child moves to the next skill only after **showing mastery**. The rule, simple enough to explain to a teacher in one sentence:

> **A skill is mastered when at least 4 of the learner's last 5 problems were answered correctly on the first try, on at least 2 different days.**

- **Only the first answer to each problem counts.** Getting it right after a hint or a second try is good learning, but it doesn't show mastery yet.
- **Two different days** shows the skill has stuck, not just been remembered for one session. Days are counted in **local time** (`TIMEZONE`, `Africa/Nairobi` by default).
- **Only the latest 5 problems count**, so if a child starts getting a skill wrong again, it goes back to *practising*.
- **The quick check:** a skill the placement check didn't reach, or from a **lower grade** than the child has already mastered, counts as mastered once the child gets **their first 2 problems on it right** first try (and keeps getting it right). Any wrong answer, and the normal rule applies. This catches easy skills a short placement check had no time for, and skills added in an update, so a strong child isn't held back for two days on work they already know. New skills at the child's own level always need the normal rule. The class view marks skills mastered this way, and those the placement check found known, as **mastered by a check**, so a teacher can see which ones rest on a few answers rather than practice.
- The tutor then offers the **next skill**: the first one in teaching order that isn't mastered yet and whose prerequisites all are. Skills the latest placement check found known count as mastered too. A new learner who hasn't done the check starts at the first skill.
- **Term assessments** are kept apart from all of this. Before and after a term, each learner answers the same fixed questions for their grade (`backend/assessment/items.yaml`, EGMA-style: number identification, quantity discrimination, missing number, addition, subtraction). They get no hints and no right-or-wrong, only "Thank you." The answers are stored in their own tables and never count towards mastery or practice, so measuring a child never changes what they are taught. Resetting a learner's progress keeps them, so a term's pre and post can still be compared. Changing any item means bumping the bank's `version`: scores are compared only within one version.

- **Easier, then harder, within a skill.** Each problem is tagged by how big its numbers are for the skill, whether it needs regrouping (carrying, borrowing, bridging through 10), and whether the child reads a picture, plain symbols or words. Practice starts a skill with small numbers, moves to bigger ones after a right first try, and to the biggest after three in a row; a wrong first try goes back to small numbers. Skills whose numbers aren't amounts (shapes, days, clocks) aren't stepped. This only chooses which problem comes next: the mastery rule above is unchanged. See `backend/services/difficulty.py`.

Mastery is per skill, not per grade. The rule is in `backend/services/mastery.py`.

### 2. Teach at the right level, not the right grade
Many Grade 3 learners are still working at a Grade 1 level in maths. A short, friendly **placement check** finds where each child really is, and the engine starts them there. This is the idea behind **Teaching at the Right Level (TaRL)**, one of the best-evidenced approaches in education research, used widely in Kenya and across Africa.

How the placement check works (`backend/services/placement.py`):

- It is **short**: at most 12 problems, and fewer for a child who is struggling. It has two parts, so **every topic gets a look**, not only the biggest one:
  1. **Number skills** (counting, adding, taking away, tens and ones), at most 5 questions. It starts with a Grade 1 skill, then asks about skills near the middle of what is still unknown. After a wrong answer it asks only below that grade.
  2. **One question per topic** (money, time, shapes, fractions, patterns), at the child's level from the number skills, or a grade higher if they got none of those wrong. The number skills only go up to Grade 2, so only the topics can show a child is at Grade 3. After a wrong topic answer, the next topics are asked a grade lower. Then, while there is room: an easier question in each topic answered wrong, and a harder one in each answered right.
- One right answer marks the skill **and everything it needs** as known. For a word to tap (one of three), **two right answers** are needed, because a lucky guess is easy.
- One wrong answer marks **only that skill** as not known yet. The skills built on it aren't asked about, and get the quick check in lessons. So a careless slip costs a strong learner a few quick checks, not a re-teach of everything above it.
- A child who gets **none of the first 3 right** stops there, so a child who is struggling isn't put off. They simply start at the beginning. The check also ends after 5 wrong answers in all.
- The child is **not told** whether each answer was right, and there are no hints. It's for finding the right level, not for marking.
- Known skills count as **mastered**, and are reviewed the next day to confirm it. If the learner gets one wrong after the check, it goes back to the normal mastery rule. A skill the check didn't reach gets the **quick check** in lessons (two right answers), so a short check costs strong learners very little. Nothing is skipped by guessing.
- Teachers can **re-run** it at any time. The newest result replaces the one before. Placement problems don't count towards the mastery rule.

### 3. Concrete → Pictorial → Abstract (CPA)
Show maths before writing it:

| Stage | Example for 5 + 3 |
| --- | --- |
| Concrete | Tap and move 5 mangoes, then 3 more, and count them all |
| Pictorial | A ten-frame with 5 dots and 3 dots, or jumps on a number line |
| Abstract | `5 + 3 = 8` |

Visual tools to build: counters, ten-frames, number lines, base-ten blocks (tens and ones), Kenyan coins and notes, clocks, and shapes.

### 4. Hints, not answers (the hint ladder)
When a child is stuck or wrong, the tutor **does not give the answer**. It climbs a ladder, one step at a time:

1. **Nudge:** "Start at 5. Count on 3 more."
2. **Picture:** the counters or number line appear.
3. **Worked example:** a *similar* problem is solved step by step.
4. **Try again:** a new problem of the same kind, so the child does it themselves.

For example, a child stuck on `9 + 4 = ?`:

| Step | The child hears | The screen shows |
| --- | --- | --- |
| Nudge | "Make 10 first. How many more does 9 need to make 10?" | — |
| Picture | "Fill the ten-frame first. Then count the dots that are left over." | A ten-frame with 9 dots, plus 4 more |
| Worked example | "Here's one I solved. Now you try yours the same way." | `8 + 7`: 8 needs 2 more to make 10. Take 2 from 7, that leaves 5. 10 + 5 = 15 |

Rules the code enforces, with tests:
- Hints use the problem's **own numbers** ("Start at 6…", not "Start at the first number…").
- The nudge and picture **never say the answer**.
- The worked example is a **different problem of the same kind, using the same strategy, with a different answer**. Showing `8 + 4 = 12` to a child stuck on `7 + 5` would give their answer away.
- When the answer checker recognises a mistake, the ladder **starts at the step it suggests**, often the picture.

The ladder is built in `backend/services/hints.py`.

### 5. Learn from wrong answers (misconceptions)
A wrong answer tells us *what* the child doesn't understand yet. The answer checker recognises common patterns and responds to the actual mistake:

| Problem | Wrong answer | Likely misconception | Response | Status |
| --- | --- | --- | --- | --- |
| 7 + 5 | 75 | Joins the digits instead of adding | Count objects. Revisit what "+" means | Built |
| 6 + 3 | 8 | Counts the starting number when counting on | Number line: start *on* 6, then jump 3 | Built |
| Count 17 mangoes | 71 | Writes a teen number backwards ("seventeen" says the 7 first) | One bundle of ten and 7 loose sticks: write the ten first | Built |
| Count 17 mangoes | 107 | Writes ten, then the ones ("kumi na saba", "ten and seven") | Place-value cards: lay the 7 over the 0 of the 10 | Built |
| 27 + 15 | 32 | Forgets the ten made by the ones | Base-ten blocks: swap 10 ones for 1 ten | Built |
| 27 + 15 | 312 | Writes the ones total without regrouping | Base-ten blocks: swap 10 ones for 1 ten | Built |
| 23 + 14 | 10 | Adds every digit as ones | Place-value chart: tens under tens | Built |
| 23 + 14 | 73 | Writes the digits of the answer backwards | Point to the tens place and the ones place | Built |
| 4 + ? = 10 | 14 | Adds the numbers shown instead of finding the missing part | Ten-frame: show the gap | Built |
| 52 − 17 | 45 | Subtracts the smaller digit from the bigger one in each column | Base-ten blocks: break a ten into ones | Built |
| 53 − 17 | 46 | Breaks a ten into ones, but doesn't take it from the tens | Show the broken ten leaving the tens | Built |
| 9 − 4 | 13 | Adds instead of taking away | Cross out the ones taken away | Built |
| 7 − 3 | 5 | Counts the starting number when counting back | Number line: start *on* 7, then jump back 3 | Built |
| 8 − 3 | 3 | Gives the number taken away, not what is left | Cross out 3, count the ones left | Built |
| 30 + 40 | 60 | A ten too few (or too many) when counting in tens | Count bundles of ten aloud, one bundle per ten | Built |
| KSh 10 + KSh 5 + KSh 1 | 3 | Counts the coins, not their value | Say each coin's value, then count on from the biggest | Built |
| KSh 10 + KSh 5 + KSh 1 | 11 | Leaves out a coin | Line the coins up biggest first, push each aside when counted | Built |
| KSh 10 + KSh 5 + KSh 1 | 21 | Counts a coin twice | Line the coins up biggest first, push each aside when counted | Built |
| KSh 15, paid with KSh 20 | 35 | Adds the price and the money paid | Play shop: count the change back from the price | Built |
| KSh 37, paid with KSh 100 | 73 | Ten out when finding change | Count up in two jumps: to KSh 40, then in tens to KSh 100 | Built |
| Clock at half past 3 | 4 | Reads the number the hour hand is going towards | Move a clock's hands slowly from 3 o'clock to 4 o'clock | Built |
| Clock at 7 o'clock | 12 | Reads the long (minute) hand as the hour | Name the hands, and read the short hand first | Built |
| Clock at half past 3 | 30 | Gives the minutes, not the hour | Say "half past" for the long hand, then read the short hand | Built |
| Clock at quarter to 4 | 3 | Names the hour just passed at quarter to | Quarter to 4 is 15 minutes before 4 o'clock: move the long hand on to 12 | Built |
| 8 o'clock to 1 o'clock | 7 | Takes away across 12 o'clock | Count on round a clock face: to 12, then on to 1 | Built |
| 8 o'clock to 11 o'clock | 4 | Counts the hour numbers, not the hours between them | One jump per hour; count the jumps | Built |
| 8 o'clock to 11 o'clock | 11 | Gives the end time, not how long | Ask "how long?", then count the jumps on a clock | Built |
| The day after Tuesday | Monday | Mixes up before and after | Say the days in order with day cards in a line; 'after' is a step forward | Built |
| The day after Tuesday | Tuesday | Gives the day in the question | Say the days in order and stop on the next one | Built |
| The day after Tuesday | Thursday | Goes one day too far | One step along the day cards, not two | Built |
| A square | rectangle | Mixes up squares and rectangles | Measure the sides with a strip of paper: a square's 4 sides all match | Built |
| I have 5 straight sides | hexagon | Mixes up pentagons and hexagons | Count the sides of real things: a hexagon has 6, like a honeycomb cell | Built |
| Corners of a pentagon | 6 | Counts the first corner again on the way round | Mark the first corner; stop when you reach the mark | Built |
| Corners of a pentagon | 4 | Stops one short | Mark the first corner; keep going until you are back at it | Built |
| Sides of a circle | 1 | Counts the curved edge as a side | Run a finger round a cup: no straight part, no corner | Built |
| A triangle on its point | square | Doesn't know a shape when it is turned | Turn a paper shape slowly: still the same shape | Built |
| A triangle | square | Names a shape with one side more or fewer | Count the sides aloud before naming | Built |
| ½ of 8 | 2 | Confuses "half" with "quarter" | Share 8 mangoes between 2 children, then between 4: more children, smaller shares | Built |
| 2, 4, 6, 8, ? | 9 | Counts on 1, ignoring the pattern | Say the pattern aloud, then find the jump between two numbers | Built |
| 500, 400, 300, ? | 400 | Counts up in a pattern that goes down | Ask first whether the numbers get bigger or smaller | Built |
| 5, 10, 15, 20, ? | 22 | Counts in a step they know, not the pattern's | Find the jump between two numbers first | Built |
| 2, 4, 6, 8, ? | 8 | Copies the number before the gap | Say the pattern aloud and keep going into the gap | Built |
| How many curved lines? (2 of 5) | 5 | Counts every line, not only the kind asked | Sort lines drawn on cards into a straight pile and a curved pile | Built |
| A square cut into a big and a small part | halves | Calls any 2 pieces halves, equal or not | Fold a paper shape: halves match exactly when folded over | Built |
| ½ of 10 | 8 | Takes 2 away instead of sharing into 2 | Deal real objects into 2 piles, one each, and count one pile | Built |
| ½ of 6 | 12 | Makes the number bigger instead of sharing | Share real objects: does each pile have more or fewer? | Built |
| A square cut through the middle into 2 matching parts | not equal | Calls equal parts not equal | Lay one part on top of the other: they match | Built |

The rules that recognise each mistake are in `backend/services/answer_checker.py`, alongside rules for counting, number order and place value. This list will grow, and teachers are the best people to add to it.

**Changing the wording (no Python needed):** what the app says about each mistake is in `backend/misconceptions/`, one file per sub-strand. Each entry is keyed by the mistake's id and has three parts:

```yaml
joined-digits:
  feedback: >-        # said to the child: one or two short, kind sentences (20 words at most)
    You put the numbers side by side. Let's add them by counting them all together.
  teacher_note: >-    # for the class view: an example in brackets, then what helps
    Writes the two numbers next to each other (7 + 5 = 75). Revisit what '+' means.
  class_activity: >-  # something to do with the whole class
    Hold up 7 bottle tops in one hand and 5 in the other...
```

Edit the text, keep the id, and run `make test`. The app refuses to start if an id has a rule but no entry, or an entry but no rule. `make misconceptions` lists how many mistakes each skill recognises. Every skill must recognise at least 3: the tests and CI fail if one doesn't, so a new skill needs its mistakes too.

**How a mistake is matched:** the checker only looks at the problem and the child's answer. Rules are tried in order, and the first match wins. If no rule matches, the answer is simply marked wrong, and the tutor moves to the next hint-ladder step. A rule must recognise a mistake children really make, so "one less than the answer" only means *counted the starting number* for small, single-digit sums. In `58 + 18`, an answer of 75 is just a slip.

### 6. Short sessions, quick feedback, regular review
- Sessions of **10–15 minutes**.
- Feedback **immediately** after each answer.
- **Spaced review:** skills already mastered come back for one quick problem, at growing gaps, so they aren't forgotten (`backend/services/review.py`):
  - Gaps of **1, 3, 7, 14, then 30 days**. Each day of right first answers in a row moves the skill to the next gap.
  - A **wrong** first answer starts the gaps again from 1 day. A single slip keeps the skill mastered (4 of the last 5 still holds); more mistakes send it back to practising.
  - Due reviews come **first** in a lesson, as a short warm-up, most overdue first. A skill is only reviewed while the skills it needs are still mastered.
  - Skills from the placement check are first reviewed **the day after** the check.
- **Knowledge estimate (off by default, `ARCX_KNOWLEDGE=1`):** Bayesian knowledge tracing on each skill's first answers estimates the chance a learner knows it (`backend/services/knowledge.py`). The mastery rule stays the gate; the estimate only changes what comes next:
  - **Pause:** when the estimate is at least 95%, and the learner has enough right answers but all on one day, more problems today can't master the skill. It is put aside until tomorrow: the lesson moves to another open skill, or says "come back tomorrow". A learner still short of right answers is never paused.
  - **Review sooner:** the estimate fades 2% a day without practice. A mastered skill comes back on the day it falls below 80%, if that is before the schedule's day. In effect, review gaps stop growing at about 8 to 10 days.
  - Simulated learners, one skill, up to 10 problems a day (`backend/tests/test_knowledge.py`): problems to mastery fall from about 11 to 4 for a learner right 95% of the time. Review problems in 30 days rise from 6.9 to 7.5 for one right 70% of the time, and stay at 3.6 for the strong learner. Over 90 days both get more reviews (weak 15 → 23, strong 6 → 12), because the gaps stop at about 10 days.
- **Praise effort and strategy** ("You kept trying!", "You used the number line!"), not ability ("You're so smart").

### 7. Built for children who can't read well yet
- **Read everything aloud** with offline text-to-speech. The question is read when it appears, feedback after each answer, and each hint as it opens. A 🔊 button repeats the question, and maths is spoken as a teacher would say it ("6 plus what equals 10"). Words with a **recording** play that instead: real voices, bundled in `frontend/public/audio/<language>/` with a `manifest.json` mapping the exact words to Opus files. Anything without one, or a file that won't play, uses the device's voice. `npm run audio` checks the manifests and lists what is still to record (the numbers 0-20 and the children's fixed sentences). None are recorded yet: that waits on a recording budget and voice actors.
- **Pictures before text.** Keep words to a minimum.
- **Answer by tapping** big number buttons or objects, not typing.
- **Kiswahili** alongside English.
- Large touch targets, high contrast, and a calm design without clutter.

### 8. Kenyan context
Use names like Wanjiru, Otieno, Kiprop and Amina. Use shillings (KSh), mandazi, sukuma wiki, matatus, the market, and school items. Children understand faster when the story is familiar.

### 9. Visible progress for teachers and parents
A simple per-skill view, for example "Amina has mastered *add within 10* and is working on *make 10*," so a teacher can group learners and plan lessons. Built: **See class progress**, in the teachers' and parents' section of the learner screen, opens in the grown-ups' frame (a sidebar to This week, Class progress, Term report, School usage, Content packs, Teach the class and the Station timer). It starts with a few figures (learners, skills mastered, teaching groups, learners who need a look), then suggests groups of learners working on the same skill, then the **mark book**: every learner against every skill, grouped by grade, with filled, half and empty circles and the exercise book's red margin line between the names and the marks. Below it, each learner's summary and the mistakes they keep making (with a note on what helps). Each group has **Teach this group**, which opens Teach the class on that skill, and **Worksheet**, which opens a worksheet for it, so the teacher can go from what the class view shows to teaching that group. **Same mistake** groups learners who keep making the same mistake, such as writing 7 + 5 as 75, with what helps, and the same two buttons for the skill where most of them made it. **Download CSV** saves the class view as a file on the teacher's computer, one row per learner and one column per skill, for records and reports. It holds the learners' nicknames, so the page reminds the teacher to keep it with class records.

**Term report**, also in the teachers' and parents' section, is where a teacher starts the term assessment for the class (pre at the start of term, post at the end). Each child then gets it the next time they choose their name, before any lesson: the same fixed questions for everyone in the grade, read aloud, with no hints and no marks, only "Thank you". A child who stops carries on later where they left off. The report prints on A4 (the browser's print to PDF): minutes practised, skills mastered, the mistakes learners keep making, and the change from pre to post per subtask. Nicknames only.

**School usage**, for the head teacher, shows each class week by week: minutes practised, practice sessions, and how many learners practised. It is worked out on the hub, and nothing leaves it.

**This week**, also in the teachers' and parents' section, is the class view boiled down for a teacher's phone (360 px and up): up to three groups to teach, the skills most learners are working on. Each group says, in one sentence, what they are learning and the mistake most of them keep making, lists the learners, and offers **Teach the class** (one tap, and the lesson is running on that skill) and **Worksheet**, plus the mistake's class activity. Every word comes from code and the catalogues, never the AI model.

### 10. Whole-class teaching on one screen
Most Grade 1–3 classrooms have 40 or more children and one device at most, often the teacher's laptop. **Teach the class** (in the teachers' and parents' section, and in the grown-ups' sidebar) turns that one screen, or a projector or TV, into a teaching board. The teacher picks a skill. ARC<sub>x</sub> shows a big problem with its picture (counters, ten frames, coins, clocks). The class answers on slates or aloud, then the teacher can use **Show how**, which steps through the same hint ladder a learner gets, or **Show the answer**. **Go back a step** switches to the skill that comes before, for a class that isn't ready yet. **Watch for these mistakes** lists the mistakes this skill's problems can show, with what helps, so the teacher knows what to look for on the slates. Once the answer shows, ARC<sub>x</sub> asks **How many got it?** The teacher taps Most, Some or Few. Most: try one more, then **Move on** to the skill that builds on this one. Some: go through it together with Show how and ask a child who got it to explain. Few: go back a step, or count it out with real objects. The tap only changes the advice; it isn't saved. **Worksheet** prints 10 problems for the skill, with their pictures, for children to work on paper. A second page is the answer key: next to each answer are the common wrong answers, each pointing to what that mistake means and what helps, so marking a pile of books also tells the teacher who needs which help. For **station rotation**, where groups take turns at the one device while the others work with slates or objects, **Station timer** (in the teachers' and parents' section, and in the grown-ups' sidebar) runs a big countdown for each group's turn, 3 to 20 minutes, with the groups named as the class knows them ("Lions", "Zebras") or numbered, and when it ends says the next group aloud and starts their turn. Pause, Next group and Stop are there for the teacher. Nothing is saved. No child data is saved, and it works without the AI or the internet.

## Where the AI model fits

The model adds value where language matters:

- **Word problems:** turning a known sum (from the generator) into a short Kenyan story. Code checks that the story uses the right numbers.
- **Re-explaining** in simpler words, or in Kiswahili. Tried on `qwen2.5:1.5b` for "Explain it another way": it nearly always worked out the answer ("So 9 + 3 = 12") even when told not to, and some explanations had wrong maths ("70 + 20 … 150"). Checks in code caught most, but not a wrong step built from the right numbers. So "Explain it another way" is written in code: the same problem taught with a second method. Re-explaining with the AI needs a stronger model.
- **Varied, warm feedback**, so the app doesn't feel robotic.
- **"Ask me a maths question" mode:** the existing free-question chat (`/api/tutor/ask`). This stays as a secondary mode, kept on maths topics. The AI turns the question into a sum and explains it, and code calculates and checks the answer where possible (see the [FAQ](#what-happens-if-a-child-asks-a-question-the-system-doesnt-know)).

## How we will know it works

- **Automated:** tests for every skill's generator, checker and misconception rules. An evaluation set to measure how well the AI's wording follows the rules.
- **With learners:** short pre- and post-checks per skill during field testing with real classrooms. The question is always "did the child learn?", not "did the child enjoy chatting?"

## Frequently asked questions

### Are the answers already stored somewhere?
No. Each skill holds a **recipe**, not a list of questions. For "add within 20", the recipe is: pick two numbers whose sum is 20 or less, and the answer is their sum. Each time a problem is needed, the code picks new numbers (say 8 and 5) and calculates the answer (13). The variety is effectively endless, and every answer is correct because it was calculated, not guessed.

### What happens if a child asks a question the system doesn't know?
That depends on the mode:

- **Lesson mode (the main experience):** the tutor asks the questions and the child answers. Every question comes from the engine, so there are no "unknown" questions.
- **"Ask a question" mode:** the child types or says their own question. This mode **uses the AI model**, so open questions still get a helpful answer. The work is split:
  1. **The AI translates.** It turns a word problem ("Wanjiru has 5 mangoes and buys 3 more") into a sum: `5 + 3`. Code uses the sum only if it has the story's two numbers and the sign the story's words give.
  2. **The code calculates.** It works out `8` and explains the steps. Adding and take-away sums the child types are explained in code without the AI. For other sums (`3 × 4`, `12 ÷ 3`) the AI explains, and code checks its answer.
  3. **If the code can't check it** (three numbers in a story, halves, sharing, or the AI's answer is wrong), the child gets a kind "I'm not sure, ask your teacher" reply. Unchecked maths is never shown.
  4. **If the question has no numbers,** the tutor gently steers back to maths without asking the AI.

### So is the AI being removed?
No. The AI is given the job it's good at, **language**, and kept away from the job it's bad at, **reliable arithmetic**.

### Will the tutor keep learning over time?
Yes, in three different ways:

| Kind of learning | How it happens | Where |
| --- | --- | --- |
| **It learns each child** | The engine records what each child has mastered, which mistakes they repeat, and what needs review, and picks tomorrow's problems from that | On the device. No model training |
| **The project gets better** | Teachers add skills, common mistakes, hints and explanations as data files | In this repository. Every learner benefits from the next update |
| **The AI model gets better** | Fine-tuning a small model on teacher-reviewed examples, so its wording is simpler, warmer and more Kenyan | Done by maintainers, offline, and shipped as a normal update |

### Will the model be fine-tuned on what children type?
No. The model **never learns live from children**:

- **Safety.** Children's input could teach it wrong or unsafe things.
- **Privacy.** Training on children's data would mean sending it off the device, which breaks our [privacy rules](CHILD_SAFETY.md#data-and-privacy).
- **Hardware.** The laptops we target can't train models.

Fine-tuning data will come from examples written or approved by teachers. Two more rules apply:

- **It needs a test first.** We'll fine-tune only after the evaluation set exists, so we can prove the new model is actually better.
- **The maths stays in code.** Fine-tuning improves wording, not arithmetic. Even a fine-tuned small model can get sums wrong.

## Checklist for contributors

Before opening a PR that affects learning, ask:

- [ ] Does this help a child **understand**, or just give them an answer?
- [ ] Is every correct answer computed in **code**?
- [ ] Does it work for a child who **can't read well**?
- [ ] Does it follow the **hint ladder** instead of revealing answers?
- [ ] Is the content **CBE-aligned** (see [CURRICULUM.md](CURRICULUM.md)) and **child safe** (see [CHILD_SAFETY.md](CHILD_SAFETY.md))?
- [ ] Does it still work **fully offline**?
