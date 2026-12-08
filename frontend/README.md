# Frontend

Vue 3 + Vite web app. Learners pick their card, take a placement check, then practise one problem at a time with big number buttons, kind feedback and hints. Grown-ups get class progress, Teach the class, worksheets and a station timer.

| File | What it does |
| --- | --- |
| `src/App.vue` | Choose a learner, then the placement check (new learners only), then the lesson |
| `src/components/LearnerPicker.vue` | List learners, or make a learner card (nickname and animal). From 7 learners, a child taps the first letter of their name (or a teacher types it, Enter opens the only match) to find their card. "For teachers and parents" opens the grown-ups' screens, shows whether the AI helper and Read aloud work on this computer (and how to fix them), and re-runs a learner's placement check |
| `src/components/PlacementView.vue` | The placement check: a few questions to find where a new learner should start |
| `src/components/LessonView.vue` | One problem at a time: answer, feedback, hints, next problem |
| `src/components/NumberPad.vue` | Big number buttons (laptop number keys, Backspace and Enter work too) |
| `src/components/GrownUpsFrame.vue` | The grown-ups' frame: a sidebar to Class progress, Teach the class and the Station timer, and back to the learners |
| `src/components/ClassView.vue` | Class progress: figures, teaching groups, the mark book (every learner against every skill) and each learner's mistakes |
| `src/components/Icon.vue` | Line icons for buttons and navigation (Lucide shapes, copied in). Use these, never emoji, for icons |
| `src/components/TeachView.vue`, `WorksheetView.vue`, `StationTimer.vue` | Teach the class on one screen, its printable worksheet (shown as paper on screen; printed without the sidebar) and the station timer |
| `src/components/HintPanel.vue` | The hint ladder, one step at a time |
| `src/components/ProblemVisual.vue` | Draws emoji to count (tap each one to count it), ten-frames, number lines and tens-and-ones blocks |
| `src/lib/api.js` | Calls the backend at `/api` |
| `src/lib/speech.js` | Read-aloud: turns maths into words and speaks with an on-device voice |
| `src/lib/focus.js` | Takes focus off a button after a mouse or touch click, so Enter always checks the answer |
| `src/lib/i18n.js`, `src/locales/en.json` | Every word the app shows or says: `t('lesson.next')` looks it up in `en.json`. Write new words there, never straight into a component: a test fails on hard-coded text (`src/lib/hardcoded.js`) and on keys missing from `en.json` |
| `src/lib/outbox.js` | Lesson answers given while the hub can't be reached wait here (in the browser) and are sent in order when it's back |
| `public/sw.js`, `public/manifest.webmanifest` | The offline app: the service worker keeps the app on the device so it opens without the hub (https or localhost only), and the manifest lets it be installed to a home screen |
| `scripts/no-external-urls.js` | Runs after every build: fails if the built app names any web address, so nothing loads from the internet |
| `src/lib/device.js` | Where answers come from: a random device id and answer counter kept in the browser, and a session id per start |
| `src/lib/placement.js` | Decides when a learner takes the placement check (new learners only) |
| `src/lib/counting.js` | Picks the emoji to count (mangoes, goats, balls...) and names them in counting questions |

```bash
npm ci
npm run dev     # http://localhost:5173
npm run build   # production build in dist/
```

The backend must be running (see [../docs/SETUP.md](../docs/SETUP.md)). In development, Vite sends `/api` requests to `http://localhost:8000`. To use a backend on another port, set `VITE_API_TARGET`:

```bash
VITE_API_TARGET=http://localhost:8001 npm run dev
```

Rules for this app:
- **Offline only:** no CDNs, remote fonts or remote images. Bundle every asset.
- **For children aged 6–9:** big touch targets (at least 48px, 56px on touch screens), high contrast, light and dark mode, and short text.
- **No scrolling on a laptop.** The learner picker, the lesson, the placement check, My path, Teach the class and the station timer fit one laptop screen. Class progress and the worksheet are documents and scroll. The lesson and the placement check fit one laptop screen (checked at 1366×768 and 1280×720): from 900px wide in landscape, `.work` in `src/style.css` puts the problem on the left and the answer and pad on the right, with keys and the question sized from the screen height. Phones and portrait tablets get one column that scrolls, since scrolling by touch is easy.
- **Two densities, one set of tokens** (`src/style.css`): the children's screens use 20px type and big buttons; the grown-ups' screens sit in `.frame` (15px type, 36px controls, 44px on touch screens, hairline borders). Colour goes into content (the marks, the counting pictures), not into the chrome.
- **Never show the answer before the child gives it.** A number line's `blank` box stays empty, and `misconception` ids are for teachers, not children.
- **Accessible:** real `<button>`s and labelled inputs, one polite live region for feedback, and visible focus outlines.
- **Read-aloud uses on-device English voices only.** Windows, Android, macOS, iOS and Chromebooks include them. On Linux, install speech packages (for example `speech-dispatcher` and `espeak-ng`), or the 🔊 buttons stay hidden. The on/off choice is saved on the device.

Run the tests with `npm test`. They use [Vitest](https://vitest.dev) with [Vue Test Utils](https://test-utils.vuejs.org) on a small browser-like DOM ([happy-dom](https://github.com/capricorn86/happy-dom)), so no browser is needed:

- `src/lib/*.test.js`: read-aloud text, focus handling, when to show the placement check, emoji picking
- `src/components/*.test.js`: the number pad, pictures (tapping to count, take-away), the lesson, placement and learner screens, with the backend API mocked
- `src/App.test.js`: which screen each learner sees
