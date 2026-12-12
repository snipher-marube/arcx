# Manual: a Linux computer as the hub

This manual turns an Ubuntu, Debian or Linux Mint computer into a school's ARC<sub>x</sub> hub: the class's tablets and phones use the tutor on that computer, over Wi-Fi, with no internet. It is for whoever looks after that computer. Allow about 30 minutes the first time.

**What you need**

- A computer with **Ubuntu, Debian or Linux Mint, 64-bit**, **4 GB of RAM** or more (8 GB is better) and **3 GB of free disk space**. A laptop works well: its battery keeps the class going through a short power cut.
- **The internet once**, for the download and the AI helper. After that, none.
- **Wi-Fi:** the school's Wi-Fi, or the computer's own Wi-Fi to make a hotspot (most laptops can).
- **The children's tablets or phones**, with Chrome or another up-to-date browser. About 40 at once is fine ([measured](../INSTALL.md#how-many-learners-one-computer-can-serve)).

## 1. Install ARC<sub>x</sub> (once)

1. Download **`arcx_<version>_amd64.deb`** from the [latest release](https://github.com/snipher-marube/arcx/releases/latest) (under **Assets**) or the [ARC<sub>x</sub> download page](https://blwi.org/en/tally-ai/download/).
2. Open a terminal in your **Downloads** folder (in the Files app, right-click the folder → **Open in Terminal**) and run, with the real file name:

   ```bash
   sudo apt install ./arcx_0.20.0_amd64.deb
   ```

   Type your computer password when asked. This also installs the voices for **Read aloud**, and **Ollama**, the AI helper (needs the internet; several minutes). If Ollama fails, ARC<sub>x</sub> still installs: lessons don't need it.

## 2. Open it the first time

1. Open **ARC<sub>x</sub>** from the app menu (or type `arcx` in a terminal).
2. A **black window** opens, then the tutor opens in the browser. The window says:

   ```
   ARCx is running at http://127.0.0.1:8765/
   Keep this window open while learners use the tutor. Close it to stop.
   ```

   **Keep the black window open** whenever children use ARC<sub>x</sub>. Closing it stops the tutor for everyone.
3. The first time, with internet, it downloads the AI model (about 1 GB, once), and the window shows the progress. Lessons work while it downloads.

## 3. Choose the PINs

1. On the card screen ("Who is learning today?"), tap **For teachers and parents** at the bottom.
2. The first time, it asks you to choose PINs:
   - **Choose a PIN (4 to 8 numbers):** yours. It opens everything, including running the hub. Keep it to yourself.
   - **Teachers' PIN (optional):** a different PIN for teachers, which opens only the teaching screens. Leave it empty if you teach and run the computer yourself.
3. Press **Save and continue**. Write the PINs down somewhere safe, away from children.

The PINs can only be chosen on this computer, never from a tablet.

## 4. Let tablets and phones connect

1. Signed in with your PIN, find **This computer** on the home page.
2. Under **Tablets and phones**, tick **Let tablets and phones connect**. It says *Close ARCx and open it again to let them connect.*
3. Close the black window, then open **ARC<sub>x</sub>** again from the app menu.
4. The black window now also says where tablets go:

   ```
   Other devices on this network can open http://192.168.1.20:8765/
   ```

   **This computer** shows the same address under *On the same Wi-Fi, they open:*. Write it on the board.

To stop tablets connecting, untick the box and reopen ARC<sub>x</sub>.

## 5. Get everyone on the same Wi-Fi

**With the school's Wi-Fi:** connect this computer and the tablets to it. Use a network you trust, without strangers on it.

**With no Wi-Fi, use this computer's hotspot:**

1. Open **Settings → Wi-Fi**. Press the **⋮** menu (top right) → **Turn On Wi-Fi Hotspot…**. On Linux Mint: the network icon → **Network Settings → Wi-Fi → Use as Hotspot**.
2. It shows the hotspot's **name** and **password**. Tablets join it like any Wi-Fi.
3. On the hotspot, this computer is always **`10.42.0.1`**, so tablets open **`http://10.42.0.1:8765/`**. **This computer** lists the exact address (the black window only lists the networks that were on when ARC<sub>x</sub> opened).

The computer's Wi-Fi can't be a hotspot and join another Wi-Fi at the same time. It doesn't need the internet for lessons.

## 6. Keep it awake during lessons

- **Plug it in.**
- **Don't let it sleep:** **Settings → Power → Automatic Suspend: Off** (on battery and plugged in). The screen may still go dark; that's fine.
- **Keep the lid open.** Closing a laptop's lid usually puts it to sleep.
- **Firewall:** Ubuntu's is off unless someone turned it on. If tablets can't connect, check with `sudo ufw status`. If it says *active*, run `sudo ufw allow 8765/tcp`.

If it sleeps or ARC<sub>x</sub> closes, nothing is lost: answers already given are saved, and a tablet keeps an answer given while the computer was away and sends it when it's back.

## 7. Get the class ready

1. **Make a card for each child** under **Learners and their pictures**: a **nickname** (never a real name; letters only) and an animal, then **Make the card**. ARC<sub>x</sub> shows the child's **3 secret pictures**.
2. **Print the cards** to give each child theirs, or show them on screen.
3. **Try it on one tablet:** open the address, tap a card, tap its 3 pictures in order. The first time, the child does a short placement check ("Let's see what you already know"), then lessons start.

Then hand over to the teachers: give them the **teachers' PIN** and the address, and point them to the [teachers' manual](teachers.md). For the children: the [learners' manual](learners.md).

## Every school day

1. Switch on the computer. If you use the hotspot, turn it on (step 5).
2. Open **ARC<sub>x</sub>**. Keep the black window open.
3. Children open the address on their tablets, tap their card and their pictures. **Tip:** in Chrome, **⋮ → Add to Home screen** puts ARC<sub>x</sub> on the tablet's home screen, so children tap an icon instead of typing.
4. After school, close the black window or leave it running.

**Start ARC<sub>x</sub> by itself** when you sign in to the computer (optional):

```bash
mkdir -p ~/.config/autostart && cp /usr/share/applications/arcx.desktop ~/.config/autostart/
```

To stop that: `rm ~/.config/autostart/arcx.desktop`.

## Looking after it

**Back up once a week.** Close ARC<sub>x</sub>, then copy the folder **`~/.local/share/arcx`** (in Files: **Home**, press **Ctrl+H** to show hidden folders, then `.local/share/arcx`) to a USB stick. It holds the learners and the hub's keys. To restore, put the folder back with ARC<sub>x</sub> closed.

**Updates.** With the internet, the black window and **For teachers and parents** say when a new version is out. Download the new `.deb` and install it like in step 1 (`sudo apt install ./arcx_<new version>_amd64.deb`), with ARC<sub>x</sub> closed. Learners, PINs and the switch are kept. With no internet, a new version can come on a USB stick as an app pack ([Running a hub](../guides/hub-runner.md)).

**Privacy.** The children's progress is on this computer. Use a computer account with a password, lock the screen when you step away (**Super+L**), and if you're installing Ubuntu fresh, choose **Encrypt the new Ubuntu installation** so a lost laptop can't be read. Every child uses their pictures and every grown-up their PIN, so nobody sees another's screens. At the end of the school year, ARC<sub>x</sub> deletes the class's learners unless a teacher keeps the class ([Child safety](../CHILD_SAFETY.md)).

**Several computer users?** Each computer user has their own learners. Always open ARC<sub>x</sub> from the same user.

## Problems

| What happens | What to do |
| --- | --- |
| A tablet says it can't reach the page | Check: the black window is open; the tablet is on the **same** Wi-Fi or hotspot; the address matches **This computer** (it changes on another Wi-Fi); the firewall (step 6) |
| The black window has no "Other devices" line | The switch is off, or ARC<sub>x</sub> wasn't reopened after ticking it (step 4) |
| The address ends in a number other than `:8765` | Another program had that port, so ARC<sub>x</sub> picked a free one. Use the address shown |
| A child's pictures don't work | On your home page, **New pictures** for that child gives new ones. After 5 wrong tries, that card waits a minute |
| Nobody remembers the PIN | Close ARC<sub>x</sub> and run `arcx --reset-pins` in a terminal. This also switches tablets off. Open ARC<sub>x</sub>, choose new PINs (step 3), and tick **Let tablets and phones connect** again (step 4). Learners are kept |
| "Ask a question" says the helper isn't on | Under **This computer**, **AI helper** says why and how to fix it. Lessons work without it |
| The computer slept and tablets lost the tutor | Wake it. Turn off **Automatic Suspend** (step 6) |

Still stuck? [Open an issue](https://github.com/snipher-marube/arcx/issues) and copy in what the black window says.
