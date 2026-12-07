# Install Tally AI

This guide is for parents, teachers and schools who want to use the tutor. You don't need to know any programming. (Want to work on the code instead? See [SETUP.md](SETUP.md).)

Tally AI runs on your own computer. Learner data stays on it and is never sent anywhere. You need the internet only once, during the install.

## What you need

- **Windows 10 or 11 (64-bit)**, or **Ubuntu, Debian or Linux Mint (64-bit)**. macOS isn't supported yet.
- **4 GB of RAM** at least (8 GB is better) and about **3 GB of free disk space**.
- **The internet, once**, to download the installer, the AI helper (Ollama) and the AI model (about 1 GB). After that, it works offline.

Download the installer from the **[Tally AI download page](https://blwi.org/en/tally-ai/download/)**, or from the **[latest release](https://github.com/snipher-marube/math-tutor-ai/releases/latest)** on GitHub (under **Assets**).

## Windows

1. Download **`MathTutorSetup-<version>.exe`**.
2. Open it. Windows may say *"Windows protected your PC"*, because the installer isn't signed yet. Click **More info**, then **Run anyway**.
3. Follow the steps. You don't need an administrator password: the tutor is installed for your Windows user only.
4. When you click **Install**, the installer downloads **Ollama**, the free AI helper, if it isn't on the computer yet. This can take a few minutes. If it fails (no internet, or the window was closed), Tally AI still installs, and you can add the AI later (see [Without the AI](#without-the-ai)).
5. At the end, leave **Start Tally AI now** ticked and click **Finish**. A black window opens, then the tutor opens in your web browser.

Next time, open **Tally AI** from the Start menu (or the desktop icon, if you chose one).

## Ubuntu, Debian and Linux Mint

1. Download **`math-tutor_<version>_amd64.deb`**.
2. Open a terminal in your Downloads folder and run (put in the real file name):

   ```bash
   sudo apt install ./math-tutor_<version>_amd64.deb
   ```

   This also installs **Ollama**, the AI helper, if it's missing, and the voices for **Read aloud**. It can take several minutes.
3. Open **Tally AI** from your app menu, or type `math-tutor` in a terminal.

On Linux the tutor opens in its own window when Chrome, Chromium, Brave or Edge is installed normally (not as a Snap or Flatpak). That window has **Read aloud** switched on, which these browsers don't do by themselves. Otherwise it opens in your default browser.

## The first start

- The tutor opens in your web browser at an address like `http://127.0.0.1:8765/`.
- **The first time**, it downloads the AI model (about 1 GB, once). The black window shows the progress. Lessons work while it downloads. Only the AI extras wait for it: word problems, varied feedback and "Ask me a maths question".
- **Keep the black window open** while learners use the tutor. Closing it stops the tutor.
- Opening Tally AI again while it runs just opens the browser again.

## Without the AI

Lessons, hints, placement checks, the teacher's class view, Teach the class and the station timer all work without Ollama or the internet. The AI only adds extras. If Ollama couldn't be installed, the black window says so, and the tutor runs without them.

To add the AI later:

- **Windows:** open **Tally AI - Install the AI helper** from the Start menu. A black window downloads and installs Ollama, then the AI model. If the internet drops or the window is closed, open it again: the download carries on from where it stopped, and a half-finished install is redone. Running the Tally AI installer again does the same.
- **Linux:** run this command, then close and reopen Tally AI. It downloads the AI model on its next start.

  ```bash
  curl -fsSL https://ollama.com/install.sh | sh
  ```

## Where learner progress is kept

Progress is saved per computer user, in one file called `math_tutor.db`:

| System | Folder |
| --- | --- |
| Windows | `%LOCALAPPDATA%\MathTutor` (paste this into the File Explorer address bar) |
| Linux | `~/.local/share/math-tutor` |

- **Back up** by copying that file while the tutor is closed. To restore, put it back in the same folder.
- Uninstalling or updating the tutor **keeps** progress. To delete all progress, delete the folder.
- Each computer user has their own learners. Children using the same computer should use the same computer user.

## Updating

When Tally AI starts on a computer with internet, it checks whether a newer version is out. If there is one, the black window says so, and **For teachers and parents** (below the learners) shows **update available**. Children don't see it during lessons. Progress is always kept.

- **Windows:** click **Update now**. The tutor downloads the new version, checks the file is genuine and undamaged, then closes and opens again by itself in a minute or two. Keep the browser page open: it reloads when the new version is ready. Learners should stop for that minute. If the internet drops, click **Update now** again: the download carries on from where it stopped.
- **Linux:** download the new `.deb` from the link and run the `sudo apt install` command shown.

You can also update by hand: download the new installer from the [latest release](https://github.com/snipher-marube/math-tutor-ai/releases/latest) and install it over the old one, the same way as above. Close Tally AI first.

The check sends nothing about learners: it only asks GitHub for the latest version. To turn it off, set `MATH_TUTOR_UPDATE_CHECK` to `0` (Windows: `setx MATH_TUTOR_UPDATE_CHECK 0` in PowerShell; Linux: start it with `MATH_TUTOR_UPDATE_CHECK=0 math-tutor`).

## Uninstalling

- **Windows:** Settings → Apps → **Tally AI** → Uninstall. Ollama is a separate app: uninstall it the same way if you don't need it.
- **Linux:** `sudo apt remove math-tutor`. To remove Ollama too, follow [Ollama's Linux guide](https://github.com/ollama/ollama/blob/main/docs/linux.md#uninstall).

## Problems

**The AI is very slow, or AI replies time out.** On many laptops with a small graphics card, Ollama is much faster using only the processor. Set `OLLAMA_NUM_GPU` to `0`, then reopen Tally AI:

- Windows: open PowerShell and run `setx OLLAMA_NUM_GPU 0`
- Linux: start it with `OLLAMA_NUM_GPU=0 math-tutor`

The AI is also slower while other big programs (browsers with many tabs, video players) are running.

**The black window says the AI helper isn't installed.** Ollama's install didn't finish. Follow [Without the AI](#without-the-ai) to install it.

**The black window says the AI helper isn't running.** Start Ollama: on Windows, open **Ollama** from the Start menu; on Linux, run `sudo systemctl start ollama`. Then reopen Tally AI.

**There is no Read aloud button.** The browser has no English voice on this computer. "For teachers and parents" says so too.

- Windows: Settings → Time & language → Speech → **Add voices**, and add an English voice. Then reopen Tally AI.
- Linux: install the voices with `sudo apt install speech-dispatcher-espeak-ng`, then open Tally AI from the app menu. Chrome, Chromium, Brave and Edge only use these voices in the tutor's own window, and Snap or Flatpak browsers can't use them at all, so install one of these browsers normally (for example `sudo apt install chromium`) or use Firefox from your distribution.

**The browser didn't open.** Open it yourself and go to the address shown in the black window (usually `http://127.0.0.1:8765/`).

**Something else is using port 8765.** The tutor picks another free port by itself and shows the address in the black window. To choose one, set `MATH_TUTOR_PORT` (for example `setx MATH_TUTOR_PORT 8800` on Windows).

**Can tablets in the classroom connect to it?** Not with the installed app: it only accepts connections from the same computer, because there are no logins to protect learners' data. See "Other devices" in [SETUP.md](SETUP.md#run-the-tutor-as-one-app) if you want to set that up on a network you trust.

Still stuck? [Open an issue](https://github.com/snipher-marube/math-tutor-ai/issues) and copy in what the black window says.
