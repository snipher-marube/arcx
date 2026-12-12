# Running a hub

For the **hub admin**: the head teacher or ICT lead who looks after the computer the class's tablets connect to. Signed in with the hub PIN, the screens say **Hub admin**.

**Set up, once** (in `backend/.env`, or the installed app's settings; see [Setup](../SETUP.md#run-the-tutor-as-one-app)):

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
