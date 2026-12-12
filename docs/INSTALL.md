# Install ARC<sub>x</sub>

This guide is for parents, teachers and schools who want to use the tutor. You don't need to know any programming. (Want to work on the code instead? See [SETUP.md](SETUP.md).)

ARC<sub>x</sub> runs on your own computer. Learner data stays on it and is never sent anywhere. You need the internet only once, during the install.

## What you need

- **Windows 10 or 11 (64-bit)**, or **Ubuntu, Debian or Linux Mint (64-bit)**. macOS isn't supported yet.
- **4 GB of RAM** at least (8 GB is better) and about **3 GB of free disk space**. See [Older computers](#older-computers) for what this is based on.
- **The internet, once**, to download the installer, the AI helper (Ollama) and the AI model (about 1 GB). After that, it works offline.

Download the installer from the **[Download](DOWNLOAD.md)** page: one click for Windows or Linux.

## Windows

1. Download **`ARCxSetup.exe`** ([Download](DOWNLOAD.md)). From the releases page it is called `ARCxSetup-<version>.exe`: the same file.
2. Open it. Windows may say *"Windows protected your PC"*, because the installer isn't signed yet. Click **More info**, then **Run anyway**.
3. Follow the steps. You don't need an administrator password: the tutor is installed for your Windows user only.
4. When you click **Install**, the installer downloads **Ollama**, the free AI helper, if it isn't on the computer yet. This can take a few minutes. If it fails (no internet, or the window was closed), ARC<sub>x</sub> still installs, and you can add the AI later (see [Without the AI](#without-the-ai)).
5. At the end, leave **Start ARC<sub>x</sub> now** ticked and click **Finish**. A black window opens, then the tutor opens in your web browser.

Next time, open **ARC<sub>x</sub>** from the Start menu (or the desktop icon, if you chose one).

## Ubuntu, Debian and Linux Mint

1. Download **`arcx_amd64.deb`** ([Download](DOWNLOAD.md)). From the releases page it is called `arcx_<version>_amd64.deb`: the same file.
2. Open a terminal in your Downloads folder and run (use the file's real name):

   ```bash
   sudo apt install ./arcx_amd64.deb
   ```

   This also installs **Ollama**, the AI helper, if it's missing, and the voices for **Read aloud**. It can take several minutes.
3. Open **ARC<sub>x</sub>** from your app menu, or type `arcx` in a terminal.

On Linux the tutor opens in its own window when Chrome, Chromium, Brave or Edge is installed normally (not as a Snap or Flatpak). That window has **Read aloud** switched on, which these browsers don't do by themselves. Otherwise it opens in your default browser.

## The first start

- The tutor opens in your web browser at an address like `http://127.0.0.1:8765/`.
- **The first time**, it downloads the AI model (about 1 GB, once). The black window shows the progress. Lessons work while it downloads. Only the AI extras wait for it: word problems, varied feedback and "Ask me a maths question".
- **Keep the black window open** while learners use the tutor. Closing it stops the tutor.
- Opening ARC<sub>x</sub> again while it runs just opens the browser again.

## Without the AI

Lessons, hints, placement checks, the teacher's class view, Teach the class and the station timer all work without Ollama or the internet. The AI only adds extras. If Ollama couldn't be installed, the black window says so, and the tutor runs without them.

To add the AI later:

- **Windows:** open **ARC<sub>x</sub> - Install the AI helper** from the Start menu. A black window downloads and installs Ollama, then the AI model. If the internet drops or the window is closed, open it again: the download carries on from where it stopped, and a half-finished install is redone. Running the ARC<sub>x</sub> installer again does the same.
- **Linux:** run this command, then close and reopen ARC<sub>x</sub>. It downloads the AI model on its next start.

  ```bash
  curl -fsSL https://ollama.com/install.sh | sh
  ```

## Older computers

Measured on 2026-12-07 with ARC<sub>x</sub> 0.15.0 and the default model, `qwen2.5:1.5b`, on the laptop described in [Choosing the AI model](MODELS.md#the-test-computer) (Intel Core i5-10210U, 12 GB of memory, CPU only).

**Memory while ARC<sub>x</sub> is in use:**

| Part | Memory |
| --- | --- |
| The AI model, while loaded | about 1.2 GB |
| Ollama, the AI helper | about 40 MB |
| ARC<sub>x</sub>, after lessons and worksheets for every skill | about 70 MB |
| The browser window showing ARC<sub>x</sub> (Chromium) | about 400 MB |
| **In all** | **about 1.7 GB** |

That is on top of what the computer's system already uses. Windows 10 and 11 typically use 2 to 3 GB by themselves, so with **4 GB** ARC<sub>x</sub> works if other programs are closed, and **8 GB** leaves room to spare. Ollama unloads the model after 5 minutes without AI use, giving back its 1.2 GB.

**Speed with fewer processor cores.** Ollama was limited to fewer CPU threads, to act like a smaller processor. The table shows the median seconds per reply (the eval set, `make eval`):

| CPU threads | Word problem → sum | Question | Story | Feedback line |
| --- | --- | --- | --- | --- |
| 8 (all of this laptop) | 1.2 s | 5.4 s | 4.1 s | 2.0 s |
| 4 | 1.1 s | 5.8 s | 4.0 s | 2.1 s |
| 2 | 1.9 s | 7.1 s | 6.1 s | 3.3 s |

With 2 threads, replies took about 1.5 times as long, and none timed out. Four threads were as fast as eight. Children don't wait for stories or feedback lines: ARC<sub>x</sub> writes those in the background, between answers. Only ❓ Ask a question waits for the AI, here a few seconds. Lessons never wait for it.

What wasn't measured: this laptop's cores are fast even when fewer are used, so an older or cheaper processor (a Celeron, Pentium or Atom) will be slower than the 2-thread row; and ARC<sub>x</sub> hasn't been tried on a Raspberry Pi yet.

**Measure a computer yourself.** ARC<sub>x</sub> can measure the computer it's installed on, in a few minutes. It reads the processor and memory, then asks the AI 5 questions of each kind and times the replies. Nothing is sent anywhere, and no learner data is read.

- **Windows:** open **ARC<sub>x</sub> - Measure this computer** from the Start menu.
- **Linux:** run `arcx --benchmark` in a terminal.

A black window shows the report between two dashed lines. Please send it to the ARC<sub>x</sub> team (on [GitHub](https://github.com/snipher-marube/arcx/issues) or through BLWI), especially from older laptops: it helps us say which computers work. Without the AI it still reports the processor and memory.

**If a computer is too slow or short of memory:** close other programs first. Everything except the AI extras works [without the AI](#without-the-ai), so on a very old computer, leave Ollama out (or uninstall it). Lessons, Teach the class, worksheets and the station timer all still work.

## How many learners one computer can serve

In hub mode (tablets and phones on the same Wi-Fi, see [Choosing a setup](CHOOSING_A_SETUP.md)), one computer serves a whole class. `make loadtest` simulates 40 learners for a minute: each joins, asks for problems, sometimes asks for a hint, thinks for 2 to 6 seconds and answers (a third of them wrong). It counts how long the hub takes to reply. The target (Gate 1 in [BUILD_PLAN.md](BUILD_PLAN.md)) is 95% of replies within 300 ms, with no errors. The AI model is not used.

| Computer | Learners | Thinking time | Replies | p50 | p95 | Errors |
| --- | --- | --- | --- | --- | --- | --- |
| Laptop: Intel Core i5-10210U (4 cores), 12 GB, SSD, Linux | 40 | 2-6 s | 1,307 | 6 ms | 10 ms | 0 |
| Same laptop, 10× busier | 40 | 0.2-0.6 s | 5,826 | 13 ms | 43 ms | 0 |
| Same laptop | 120 | 2-6 s | 2,629 | 7 ms | 16 ms | 0 |
| Raspberry Pi 5, 4 GB | 40 | 2-6 s | not measured yet | | | |

Measured 8 December 2026 with ARC<sub>x</sub> 0.18.0 plus the hub changes, on the laptop itself (no Wi-Fi in between). Real Wi-Fi adds its own delay. To test a running hub from another computer: `cd backend && uv run python ../scripts/load_test.py --url http://192.168.1.20:8765` (it adds learners named Load...; delete them afterwards).

## Where learner progress is kept

Progress is saved per computer user, in one file called `arcx.db`:

| System | Folder |
| --- | --- |
| Windows | `%LOCALAPPDATA%\ARCx` (paste this into the File Explorer address bar) |
| Linux | `~/.local/share/arcx` |

- **Back up** by copying that file while the tutor is closed. To restore, put it back in the same folder.
- Uninstalling or updating the tutor **keeps** progress. To delete all progress, delete the folder.
- Each computer user has their own learners. Children using the same computer should use the same computer user.
- **Coming from Math Tutor or Tally AI (0.18 or older)?** On its first start, ARC<sub>x</sub> copies the learners from the old folder (`%LOCALAPPDATA%\MathTutor` or `~/.local/share/math-tutor`) into the new one. The old folder is left as a backup; delete it once you've checked your learners are there.

## Updating

When ARC<sub>x</sub> starts on a computer with internet, it checks whether a newer version is out. If there is one, the black window says so, and **For teachers and parents** (below the learners) shows **update available**. Children don't see it during lessons. Progress is always kept.

- **Windows:** click **Update now**. The tutor downloads the new version, checks the file is genuine and undamaged, then closes and opens again by itself in a minute or two. Keep the browser page open: it reloads when the new version is ready. Learners should stop for that minute. If the internet drops, click **Update now** again: the download carries on from where it stopped.
- **Linux:** download the new `.deb` from the link and run the `sudo apt install` command shown.

You can also update by hand: download the new installer from the [latest release](https://github.com/snipher-marube/arcx/releases/latest) and install it over the old one, the same way as above. Close ARC<sub>x</sub> first.

The check sends nothing about learners: it only asks GitHub for the latest version. To turn it off, set `ARCX_UPDATE_CHECK` to `0` (Windows: `setx ARCX_UPDATE_CHECK 0` in PowerShell; Linux: start it with `ARCX_UPDATE_CHECK=0 arcx`).

## Uninstalling

- **Windows:** Settings → Apps → **ARC<sub>x</sub>** → Uninstall. Ollama is a separate app: uninstall it the same way if you don't need it.
- **Linux:** `sudo apt remove arcx`. To remove Ollama too, follow [Ollama's Linux guide](https://docs.ollama.com/linux#uninstall).

## Problems

**The AI is very slow, or AI replies time out.** On many laptops with a small graphics card, Ollama is much faster using only the processor. Set `OLLAMA_NUM_GPU` to `0`, then reopen ARC<sub>x</sub>:

- Windows: open PowerShell and run `setx OLLAMA_NUM_GPU 0`
- Linux: start it with `OLLAMA_NUM_GPU=0 arcx`

The AI is also slower while other big programs (browsers with many tabs, video players) are running.

**The black window says the AI helper isn't installed.** Ollama's install didn't finish. Follow [Without the AI](#without-the-ai) to install it.

**"The helper isn't switched on" in Ask a question.** Open **For teachers and parents** on the learner screen: under **This computer**, **AI helper** says Off or Model not downloaded, and how to fix it. Fix it, then press **Check again**. With tablets on the classroom Wi-Fi (hub mode), only the hub computer needs Ollama: the tablets ask through it.

**The black window says the AI helper isn't running.** Start Ollama: on Windows, open **Ollama** from the Start menu; on Linux, run `sudo systemctl start ollama`. Then reopen ARC<sub>x</sub>.

**There is no Read aloud button.** The browser has no English voice on this computer. "For teachers and parents" says so too.

- Windows: Settings → Time & language → Speech → **Add voices**, and add an English voice. Then reopen ARC<sub>x</sub>.
- Linux: install the voices with `sudo apt install speech-dispatcher-espeak-ng`, then open ARC<sub>x</sub> from the app menu. Chrome, Chromium, Brave and Edge only use these voices in the tutor's own window, and Snap or Flatpak browsers can't use them at all, so install one of these browsers normally (for example `sudo apt install chromium`) or use Firefox from your distribution.

**The browser didn't open.** Open it yourself and go to the address shown in the black window (usually `http://127.0.0.1:8765/`).

**Something else is using port 8765.** The tutor picks another free port by itself and shows the address in the black window. To choose one, set `ARCX_PORT` (for example `setx ARCX_PORT 8800` on Windows).

**Can tablets in the classroom connect to it?** Yes, in hub mode. Out of the box the tutor only accepts connections from the same computer. Under **For teachers and parents → This computer**, tick **Let tablets and phones connect** and reopen ARC<sub>x</sub>. Then open the address it shows on each tablet ([A laptop as the hub](guides/hub-runner.md#a-laptop-or-desktop-as-the-hub)). By hand, the same is a grown-ups PIN and `ARCX_HOST=0.0.0.0`. Without a PIN, hub mode refuses to start. Use it only on a network you trust, such as the school's own Wi-Fi. Details are in "Other devices" in [SETUP.md](SETUP.md#run-the-tutor-as-one-app), and how many learners one computer can serve is [above](#how-many-learners-one-computer-can-serve).

Still stuck? [Open an issue](https://github.com/snipher-marube/arcx/issues) and copy in what the black window says.
