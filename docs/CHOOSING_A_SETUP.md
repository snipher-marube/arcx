# Choosing a setup

ARC<sub>x</sub> needs no internet in any setup. Pick the one that fits the devices you have.

| Setup | You need | Good for |
| --- | --- | --- |
| **One computer, one child at a time** | Any Windows or Linux computer | A home, or a school with a few computers |
| **A laptop serves the class** | One laptop; the children's tablets or phones | A school with one laptop and some tablets |
| **A Raspberry Pi 5 serves the class** | A Raspberry Pi 5 and a microSD card; the children's tablets or phones | A school that wants a hub that runs by itself, with no keyboard or screen |

## One computer, one child at a time

Install ARC<sub>x</sub> ([Install](INSTALL.md)) and open it. Each child taps their card and their secret pictures. A grown-up makes the cards under **For teachers and parents**.

## A laptop serves the class

The laptop runs ARC<sub>x</sub>; the children use it from their own tablets or phones, on the same Wi-Fi or the laptop's own hotspot. About 40 children at once on one laptop, measured ([Install](INSTALL.md#how-many-learners-one-computer-can-serve)).

1. Install ARC<sub>x</sub> on the laptop and choose the grown-ups PIN.
2. Under **For teachers and parents → This computer**, tick **Let tablets and phones connect**, and reopen ARC<sub>x</sub>.
3. Children open the address **This computer** shows, such as `http://192.168.1.20:8765/`.

Step by step, with the hotspot, sleep and privacy settings: [A Linux computer as the hub](manuals/linux-hub.md), or on Windows [A laptop or desktop as the hub](guides/hub-runner.md#a-laptop-or-desktop-as-the-hub).

## A Raspberry Pi 5 serves the class

Write the hub image to a card, set the PIN in `arcx.txt` on it, and power the Pi on. It starts its own Wi-Fi; phones that join are taken to ARC<sub>x</sub>. Its data is encrypted, and pulling the power can't damage it. The image hasn't been tried on a real Pi yet. [Hub image](HUB_IMAGE.md).

## Compared

| | One computer | Laptop hub | Pi 5 hub |
| --- | --- | --- | --- |
| Children at once | 1 | about 40 | not measured yet |
| Wi-Fi | not needed | school Wi-Fi or the laptop's hotspot | its own |
| Children open it by | sitting at the computer | typing the address | joining the Wi-Fi |
| Learners' data encrypted | with the computer's own disk encryption | with the laptop's own disk encryption | yes, by itself |
| After a power cut | reopen ARC<sub>x</sub> | reopen ARC<sub>x</sub> | starts by itself |
| Also used for other things | yes | yes | no, only ARC<sub>x</sub> |

In every setup, each answer is saved before it's confirmed, so a power cut never loses a child's work. A grown-up's screens need the PIN, and a child's lessons need their pictures.

**Home practice** works with the two hub setups: a child takes 15 problems home on a phone ([Parents](guides/parents.md)).
