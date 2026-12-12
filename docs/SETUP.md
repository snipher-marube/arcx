# Development setup

This guide takes you from a fresh machine to a running tutor, for working on the code. To just use the tutor, see [INSTALL.md](INSTALL.md). If you have `make`, the [Quick start in the README](https://github.com/snipher-marube/arcx/blob/main/README.md#quick-start-for-developers) is shorter.

## 1. Prerequisites

| Tool | Version | Why | Install |
| --- | --- | --- | --- |
| Git | any | Source control | https://git-scm.com |
| Python | 3.14 | Backend | uv installs it for you (`backend/.python-version`), or https://www.python.org/downloads/ |
| uv | latest | Python package manager | https://docs.astral.sh/uv/getting-started/installation/ |
| Node.js | 20+ (22 LTS recommended) | Frontend | https://nodejs.org |
| Ollama | latest | Runs the model locally | https://ollama.com/download |
| make | any | Optional shortcuts | Preinstalled on Linux and macOS. On Windows, use WSL or the manual commands below |

**Hardware:** 4 GB of RAM minimum, 8 GB recommended, and about 2 GB of free disk space for the default model. No GPU needed.

## 2. Get the code

```bash
git clone https://github.com/<your-username>/arcx.git   # your fork
cd arcx
git remote add upstream https://github.com/snipher-marube/arcx.git
```

## 3. Backend

```bash
cd backend
uv sync                    # creates .venv and installs dependencies + dev tools
cp .env.example .env       # Windows PowerShell: Copy-Item .env.example .env
uv run fastapi dev main.py # http://localhost:8000
```

Open http://localhost:8000/docs for the interactive API docs.

## 4. The model (Ollama)

```bash
ollama pull qwen2.5:1.5b   # one-time download, about 1 GB
ollama list                # check that it's installed
```

Ollama runs as a background service on port `11434`. If it isn't running, start it with `ollama serve`.

**Trying other models:** set `OLLAMA_MODEL` in `backend/.env`. [Choosing the AI model](MODELS.md) compares `qwen2.5:0.5b`, `llama3.2:1b` and `gemma3:1b` with the default on the evaluation set. If you find one that works better for Lower Primary learners, open an issue with its `make eval` results. `make benchmark` gives a quick report on this computer and the model's speed (the same as "Measure this computer" in the installed app).

## 5. Frontend

```bash
cd frontend
npm ci
npm run dev                # http://localhost:5173
```

Open http://localhost:5173, make a learner card, and try a lesson. Vite sends `/api` requests to the backend on port 8000. If your backend runs elsewhere, start Vite with `VITE_API_TARGET=http://localhost:8001 npm run dev`.

## Run the tutor as one app

For a classroom or family device, you don't need two terminals. Build the web app once, and the backend serves it:

```bash
make start                 # builds the app, then http://localhost:8000
```

Without `make`:

```bash
cd frontend && npm run build
cd ../backend && uv run fastapi run main.py --host 127.0.0.1 --port 8000
```

Open http://localhost:8000. After pulling new code, run `make start` again so the app is rebuilt.

**Other devices (hub mode):** by default the tutor only listens on this computer (`127.0.0.1`). To let tablets and phones on the same Wi-Fi use it, set a grown-ups PIN (below) and `ARCX_HOST=0.0.0.0`:

```bash
ARCX_HOST=0.0.0.0 make start              # PIN in backend/.env, or add ARCX_ADMIN_PIN=2580
```

The desktop app (`launcher.py`) reads the same settings from the environment or `backend/.env`; its port is `ARCX_PORT` (default `8765`). At start it prints the address other devices should open, such as `http://192.168.1.20:8765/`. Without a PIN, hub mode refuses to start and says why: otherwise any child on the Wi-Fi could open class progress or delete learners. Use it on a network you trust, such as a school's own Wi-Fi with no internet guests. If devices can't connect, check that the computer's firewall allows the port.

**When the hub drops out:** if a tablet loses the hub mid-lesson (Wi-Fi drops, the hub restarts), the child can still answer the problem on screen. The tablet says "Saved! We'll check it when the tutor is back." and sends the answer when the hub returns, counted once. Over `http://` the page must stay open meanwhile. On `localhost`, or over HTTPS (below), the app is also kept on the device, so it opens without the hub and can be installed to a phone's home screen: browsers only allow this on secure pages.

**HTTPS on the hub:** set `ARCX_HTTPS=1` (with hub mode) and start the desktop app (`launcher.py`; `make start` stays on HTTP). On first start the hub makes its own certificates with `openssl` (on Raspberry Pi OS, Debian and Ubuntu already; otherwise the hub says so and stays on HTTP). They are kept next to the database, in `https/`:

- `ca.crt`, the hub's own certificate authority, made once. Each device trusts it once.
- `hub.crt`, the hub's certificate for its current addresses. It is made again by itself when the hub's address changes (another Wi-Fi) or it is close to expiring; devices keep trusting it.

The hub then prints `https://` addresses. **Trusting the hub on Android** (once per phone or tablet):

1. In Chrome, open the hub's address, for example `https://192.168.1.20:8765/`. Chrome warns that the connection isn't private: tap **Advanced**, then **Proceed**.
2. Open `https://192.168.1.20:8765/api/hub/ca.crt`. The file `arcx-hub-ca.crt` downloads.
3. In **Settings**, search for **CA certificate** (usually *Security → More security settings → Encryption and credentials → Install a certificate → CA certificate*). Tap **Install anyway** and choose `arcx-hub-ca.crt`. Android asks for the phone's screen lock if it has none: one is needed for user certificates.
4. Close Chrome fully and open the hub's address again: no warning, and the menu offers **Install app**.

On the hub computer itself, its own browser warns the same way unless `ca.crt` is trusted there too. To start again from scratch (for example a new CA), stop the hub and delete the `https/` folder; every device then trusts the new `ca.crt` once. `ca.key` is the CA's private key: anyone with it could pretend to be the hub, so it stays on the hub (readable only by its user) and is never shared.

**Several classes on one hub:** every install starts with one class. There is no screen for adding classes yet; on the hub, with its PIN:

```bash
TOKEN=$(curl -s -X POST localhost:8000/api/hub/unlock -H 'Content-Type: application/json' \
  -d '{"pin": "2580"}' | python3 -c 'import json, sys; print(json.load(sys.stdin)["token"])')
curl -X POST localhost:8000/api/classes -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' -d '{"name": "Grade 2 East", "grade": 2}'
```

With two or more classes, a teacher sets each device's class on Teacher home (**Cards this device shows**); the card screen then shows only that class's cards, and children can't switch. See [API.md](API.md#classes).

**Grown-ups PINs:** the grown-ups' screens always need a PIN. On first start, **For teachers and parents** asks to choose one (on the computer itself, never from a tablet), with teachers' own if wanted; forgotten, reset it with `uv run python -m services.pins reset` in `backend/`. Or set `ARCX_ADMIN_PIN` (4 to 8 digits) in `backend/.env`, which wins and is needed for hub mode. Add `ARCX_TEACHER_PIN` (a different 4 to 8 digits) to give teachers their own PIN: it opens only the teaching screens, and `ARCX_ADMIN_PIN` then opens only running the hub (see [Running a hub](guides/hub-runner.md)). A teacher types the PIN once per browser tab; it then works for 8 hours, or until the tutor restarts. With a PIN set, class progress, re-running a placement check, resetting or deleting a learner, and installing an update all need it. Learners can still pick their card, do their first placement check and practise without it. After 5 wrong PINs in a row, that device must wait a minute.

```bash
ARCX_ADMIN_PIN=2580
```

## 6. Run the checks

```bash
cd backend
uv run pytest              # tests (no model needed)
uv run ruff check .        # lint
uv run ruff format .       # format
uv run python ../scripts/power_pull_test.py --cycles 20   # kill it mid-answer; nothing lost (Linux, macOS)
uv run python ../scripts/load_test.py --clients 3 --duration 5   # quick load test (make loadtest: 40 learners)
```

```bash
cd frontend
npm run build
```

These are the same checks that CI runs on every pull request.

## Keeping your fork up to date

```bash
git checkout main
git fetch upstream
git merge upstream/main
git push origin main
```

## Troubleshooting

| Problem | Fix |
| --- | --- |
| `503 Cannot reach Ollama` on `/api/tutor/ask` | Ollama isn't running. Run `ollama serve`, and check `OLLAMA_BASE_URL` in `.env` |
| `503 Model ... is not installed` | Run `ollama pull qwen2.5:1.5b`, or set `OLLAMA_MODEL` to a model shown by `ollama list` |
| Browser shows a CORS error | Add your frontend URL to `CORS_ORIGINS` in `backend/.env` (it takes a JSON list) |
| `ModuleNotFoundError` when running the backend | Run commands from inside `backend/` with `uv run ...` |
| `504 The tutor took longer than ... seconds` | The machine is slow or the model is still loading. Retry, raise `OLLAMA_TIMEOUT` in `.env`, or use a smaller model |
| Responses are very slow | On a laptop with a small GPU, set `OLLAMA_NUM_GPU=0` in `.env` to use only the CPU (on one test laptop: about 25 tokens a second instead of 0.6). Otherwise try a smaller model (`qwen2.5:0.5b`) and close other heavy apps. The first request is slower while the model loads |
| `uv: command not found` | Install uv (see the link above), then restart your terminal |
| Want to start fresh with no learners | Stop the backend and delete `backend/data/`. It's recreated, empty, on the next start. This deletes **all** learner data on the device |
