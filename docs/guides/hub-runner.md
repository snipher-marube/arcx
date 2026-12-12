# Running a hub

For the **hub admin**: the head teacher or ICT lead who looks after the computer the class's tablets connect to. Signed in with the hub PIN, the screens say **Hub admin**.

## A laptop or desktop as the hub

No Raspberry Pi or server is needed: the computer ARC<sub>x</sub> is installed on can serve the class. On Linux, the [Linux hub manual](../manuals/linux-hub.md) goes through it step by step, with the hotspot, sleep, backups and problems.

1. Install ARC<sub>x</sub> ([Install](../INSTALL.md)) and open it.
2. Tap **For teachers and parents** and choose the grown-ups PIN.
3. Under **This computer**, tick **Let tablets and phones connect**. Close ARC<sub>x</sub> and open it again.
4. **This computer** now shows the address to open, such as `http://192.168.1.20:8765/`. Write it on the board.
5. Tablets and phones join the same Wi-Fi: the school's, or the laptop's own hotspot (Windows: *Settings → Network & internet → Mobile hotspot*; Ubuntu: *Settings → Wi-Fi → Turn On Wi-Fi Hotspot*). With a hotspot, no router or internet is needed.

**Keep in mind** (a [Raspberry Pi hub](../HUB_IMAGE.md) does these by itself):

- **Stay awake:** keep the laptop plugged in and stop it sleeping during lessons (Windows: *Settings → System → Power*). If it sleeps, the tablets lose the tutor until it wakes; answers given meanwhile are kept on the tablets and sent when it's back.
- **Firewall:** if Windows asks whether ARC<sub>x</sub> may use the network, choose **Private networks** and **Allow**.
- **Privacy:** the children's progress is on this computer. Give it its own password, and turn on disk encryption (BitLocker on Windows, encryption when installing Ubuntu) so a lost laptop can't be read.
- **The address can change** with another Wi-Fi: check **This computer** each time.
- **Forgotten PIN:** close ARC<sub>x</sub>, run `arcx --reset-pins`, choose new PINs, then tick **Let tablets and phones connect** again (the reset turns it off). Learners are kept.
- **Phones keeping the app:** they need the hub's HTTPS, which is set up by hand ([Setup](../SETUP.md#run-the-tutor-as-one-app)).

## Settings by hand

**Set up, once** (in `backend/.env`, or as environment variables; see [Setup](../SETUP.md#run-the-tutor-as-one-app)). `ARCX_HOST` does the same as the switch above:

```bash
ARCX_HOST=0.0.0.0        # hub mode: tablets on the Wi-Fi can connect
ARCX_ADMIN_PIN=2580      # your PIN: running the hub (needed for hub mode)
ARCX_TEACHER_PIN=4713    # teachers' PIN: teaching screens only (optional)
```

Give teachers the teacher PIN, never the hub PIN. Without `ARCX_TEACHER_PIN`, your PIN opens everything, and teachers would need it too. Start ARC<sub>x</sub>; the window shows the address tablets open (such as `http://192.168.1.20:8765`). For phones to install the app, also set `ARCX_HTTPS=1` and install the hub's certificate on each phone once ([Setup](../SETUP.md#run-the-tutor-as-one-app)).

**Running this hub** (what the hub PIN opens, under **For teachers and parents**):

| Screen | What it's for |
| --- | --- |
| **School usage** | Practice per class per week. **Send to the county**: summaries on a USB stick or by upload, only when switched on ([Child safety](../CHILD_SAFETY.md#data-and-privacy)) |
| **Content packs** | New lessons, recordings and app updates from signed packs, by USB stick or file; go back to the one before ([Packs](../PACKS.md)) |
| **Hub health** | Version, packs in use, free space, how long it's run, battery, last county export |
| **This computer** | Whether the AI helper and the read-aloud voice work, and app updates |

**Looking after it:**

- **Updates:** a hub never asks the internet. Import an app pack, and each tablet gets the new app when it next opens ARC<sub>x</sub> ([Packs](../PACKS.md)).
- **End of year:** on 1 January, learners of classes whose school year has ended are deleted, after their county summaries are sent if export is on (`ARCX_RETENTION`, on by default). Teachers see the warning from 1 October.
- **Capacity:** how many tablets one computer serves is in [Install](../INSTALL.md#how-many-learners-one-computer-can-serve).

**What you don't see** when a teacher PIN is set: the teaching screens (class progress, plan, report). Learners' names never leave the hub.

**A Raspberry Pi 5 as the hub:** flash the [hub image](../HUB_IMAGE.md) and set the PIN in `arcx.txt` on the card; no keyboard or screen needed.

Every setting: [API, configuration](../API.md#configuration).
