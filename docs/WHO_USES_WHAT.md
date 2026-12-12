# Who uses what

ARC<sub>x</sub> has six kinds of user. Each one opens a different place, gets in a different way, and sees only what they need. Pick yours. The guides say what each screen is for; the step-by-step manuals walk through the jobs: [setting up a Linux computer as the hub](manuals/linux-hub.md), [teachers](manuals/teachers.md), [helping children use it](manuals/learners.md) and [parents](manuals/parents.md).

| You are | Open | How you get in | Your guide |
| --- | --- | --- | --- |
| **A learner** (Grade 1–3 child) | The ARC<sub>x</sub> app: the desktop window, or the hub's address on a tablet | Tap your card, then your 3 secret pictures | [Learners](guides/learners.md) |
| **A teacher** | The same app: **For teachers and parents** at the bottom of the card screen opens a sign-in page | The **teacher PIN** | [Teachers](guides/teachers.md) |
| **A parent** at home | The app on your own computer | The PIN you choose the first time | [Parents](guides/parents.md) |
| **The hub admin** (whoever runs the hub: head teacher or ICT lead) | The same app, **For teachers and parents** | The **hub PIN** | [Running a hub](guides/hub-runner.md) |
| **County staff** | The county service, `https://<county server>/`. The hub never links to it | The county dashboard password | [County staff](guides/county.md) |
| **A developer** or content author | The code and these docs | GitHub | [Developers](guides/developers.md) |

## Who sees what

Grown-ups always sign in with a PIN, on their own page; going back to the learners signs them out. Each PIN opens only its own part, and every screen says whose it is: the sidebar shows who is signed in (**Teacher**, **Hub admin**, or both), and each screen is tagged **Teacher screen** or **Hub admin screen**. County pages are tagged **County staff**. With only one PIN (the hub's, or the one chosen at home), it opens both parts.

| | Learner | Teacher PIN | Hub PIN | County |
| --- | :---: | :---: | :---: | :---: |
| Lessons, My path, Ask a question | ✓ | | | |
| This week, Class progress, Term report, Check a learner's level | | ✓ | | |
| Teach the class, Station timer | | ✓ | | |
| School usage and Send to the county | | | ✓ | |
| Content packs, Hub health, app updates, This computer (AI and voice) | | | ✓ | |
| Every school's summaries, low-use alerts | | | | ✓ |

- **Learners' names never leave the hub.** County staff see only class summaries with no names, nicknames or learner ids, and nothing that counts fewer than 5 learners ([Child safety](CHILD_SAFETY.md#data-and-privacy)).
- **The hub has no link to the county service**, and the county service has no link back. Each is opened only by the people who use it.
- The server enforces this, not just the screens: a request with the wrong PIN's token is refused (`403`). See `backend/services/hub_pin.py`.
