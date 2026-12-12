# Child safety and privacy guidelines

Our users are Lower Primary learners (Grades 1–3), about **6–9 years old**. Many are still learning to read. Every contributor must follow these rules. Reviewers will check them on every PR that touches prompts, content, UI or data handling.

## Content

- ✅ Age-appropriate, kind, encouraging language. Never shame a wrong answer. Praise effort and strategy, not ability.
- ✅ Don't rely on reading alone. Pair text with pictures and read-aloud audio where possible.
- ✅ Inclusive examples that reflect Kenya's diversity of names, regions, genders and abilities.
- ❌ No violence, scary themes, romance, brands or adverts, gambling (including betting examples), alcohol, religion or politics.
- ❌ No links to external websites, and no instructions to go online.
- ❌ No stereotypes (for example, "girls are bad at maths").

## Model behaviour

- The tutor must stay **on maths topics**. Small models don't follow prompt rules reliably, so this is enforced in code first: a free question with no numbers gets a fixed, friendly reply (`backend/prompts/off_topic_reply.txt`) and never reaches the model. The system prompt (`backend/prompts/tutor_system.txt`) also asks the model to stay on maths, and model replies are capped in length (`OLLAMA_MAX_REPLY_TOKENS`).
- In "Ask a question", **a child only sees maths checked in code.** Adding and take-away sums are explained in code. For anything else, the model's explanation is shown only if code confirms its answer; otherwise the child sees a fixed reply (`backend/prompts/not_sure_reply.txt`). For a word problem the model only writes the sum, which is used only if code finds it matches the story's numbers and words; its own words are never shown. The screen also reminds children never to type their name or where they live.
- The tutor must never ask for personal information (full name, school, location, phone number).
- AI-written word problems are checked in code before a child sees them (`services/word_problems.py`): the numbers must match the sum, the answer must not be given, and stories that ask personal questions or contain links are thrown away.
- AI-written feedback lines are checked in code before a child hears them (`services/feedback_lines.py`): they must praise effort or strategy, never ability or speed, never shame, and never tell a child a wrong answer is right. Saved lines are checked again each time they are used.
- Treat model output as untrusted. Before shipping, check new prompts against tricky inputs: off-topic questions, rude messages, and attempts to make the tutor ignore its instructions.
- Correctness matters. A confidently wrong answer teaches the wrong thing. Correct answers must be computed in code, and the model never decides whether a child's answer is right (see [PEDAGOGY.md](PEDAGOGY.md)).

## Data and privacy

- **Everything stays on the device.** No telemetry, analytics, crash reporting, or remote logging.
- **The update check sends nothing about learners.** When the installed app starts, it asks GitHub once whether a newer version is out (a request for the "latest release" page, naming only the app and its version), and tells teachers and parents in "For teachers and parents". Without internet nothing happens. Set `ARCX_UPDATE_CHECK=0` to turn it off. A hub (`ARCX_HOST=0.0.0.0`) never asks: it is updated with signed app packs by USB stick or upload ([PACKS.md](PACKS.md)). See `backend/services/updates.py`.
- **Read-aloud uses on-device voices only.** Online voices (such as Chrome's "Google" voices) send the text to a server, so they are never used.
- Don't store learner questions unless a feature clearly needs it. If it does, store them locally, make deletion easy, and document it.
- Each learner gets a random id (`public_id`, a UUID) and a 6-character `learner_code`. Both are random and say nothing about the child.
- Each browser keeps a random device id and an answer counter, sent with every answer so answers can be synced without counting twice. They identify the tablet, not the child.
- An answer given while the hub can't be reached waits in that browser (the answer, the problem id and the device id; no names) until the hub takes it.
- No accounts or logins for learners. On shared devices, a learner picks a nickname or picture, never a real full name. The API enforces this as far as it can: nicknames are letters only (1–20), so phone numbers and email addresses are rejected.
- **Learner progress** (skills practised, mastery, answers) is stored only on the device, in a local SQLite file (`backend/data/arcx.db` by default). It must never be sent anywhere. Teachers and parents can view it (`GET /api/learners/{id}/progress`), reset it (`DELETE /api/learners/{id}/progress`), or delete the learner and everything about them (`DELETE /api/learners/{id}`). Before an update changes the database's layout, a copy is kept next to it (`arcx.db.bak-<version>`), so nothing is lost if the update goes wrong. Deleting the file and these copies removes all learner data on the device.
- **Learners are deleted at the end of their school year.** Every class has a school year (new classes: the current one). On 1 January the hub deletes the learners of each class whose year has ended, and everything about them; the empty class stays (`backend/services/retention.py`, on by default, `ARCX_RETENTION`). From 1 October the class view warns the teacher, with the CSV download and a **Keep the class** button that moves the class to the next year. When county export is on, a class waits until its summaries are exported (they hold no learner ids). Each deletion is logged with its counts.
- **The class progress download** ("Download CSV" in the class view) is made in the browser and saved on the teacher's computer; the app never sends it anywhere. It holds nicknames, skills and recent mistakes, and the class view reminds the teacher to keep it with class records and not share it publicly. Cells that would run as a spreadsheet formula are written as plain text.
- **Class summaries for the county** (`backend/services/aggregates.py`) are kept in the hub's `outbox` table. Per class per finished week: learners who practised, minutes, sessions, how many have mastered each skill, the mistakes most learners made, and average pre/post scores. They never hold names, nicknames, `public_id`s, `learner_code`s or learner ids (a test checks every payload). A class with fewer than 5 learners has no summary, and any number counting fewer than 5 learners is left out, so no single child can be picked out.
- **Sending them to the county is the only thing that takes data off a hub, and it is off.** It needs both `ARCX_EXPORT=1` and the county's public key in `backend/exports/county_key.txt`, which ships empty. **Neither may be set until the DPIA is complete, the county is registered with the ODPC, and the county has signed the data agreement.** When switched on, a grown-up (behind the PIN) chooses **Save on a USB stick** or **Upload now** (to `COUNTY_URL`) under School usage; nothing is sent by itself. The file (`services/exports.py`) holds only the summaries above, encrypted to the county's key (only the county can open it, even if the stick is lost) and signed with the hub's own key (made on the hub, next to the database, never leaving it), so the county knows which hub sent it and that nothing changed. A summary counts as sent only once the file is on the stick or the county accepted it. The county service (`county/`) imports only files signed by hubs it has registered, and stores only these summaries.
- **Grown-ups' screens always need a PIN**, chosen on first start on the computer itself or set in settings (`ARCX_ADMIN_PIN`, needed for a classroom hub), stored hashed. Teachers can have their own (`ARCX_TEACHER_PIN`, or chosen with it) so each sees only what they need ([Who uses what](WHO_USES_WHAT.md)). Class progress, re-running placement, resetting or deleting a learner and installing updates need it, so a child can't open them, on the same computer or the same Wi-Fi. The card screen shows children only a way to the grown-ups' sign-in page, and going back to the learners signs grown-ups out. Learners still need no account. See [SETUP.md](SETUP.md#run-the-tutor-as-one-app).
- Never commit real learner data, photos or voice recordings to this repository.

## Reporting a concern

If you see the tutor produce unsafe content, open an issue with the **Curriculum / learning content** template (leave out any personal data). For sensitive concerns, follow [SECURITY.md](https://github.com/snipher-marube/arcx/blob/main/SECURITY.md).
