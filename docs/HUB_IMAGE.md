# Hub image (Raspberry Pi 5)

A card image that turns a Raspberry Pi 5 into a school hub with no keyboard or screen (PR-30). **Not yet tested on a real Pi**: until it is, treat it as a preview.

**Status:** built in three parts, all done: the image (30a), its own Wi-Fi with a sign-in page (30b), and the read-only system with watchdog and releases (30c).

## Getting an image

- **From a release:** [download the newest image](https://github.com/snipher-marube/arcx/releases/latest/download/arcx-hub.img.xz) (`arcx-hub.img.xz`), or `arcx-hub-<version>.img.xz` for a given version on the [releases page](https://github.com/snipher-marube/arcx/releases).
- **From GitHub Actions:** Actions → **Hub image** → the latest run → artifact `arcx-hub-image` (kept 7 days), or **Run workflow** for a new one.
- **Build it yourself** on an arm64 Linux machine with Docker: build the web app and the bundle as for the Linux package ([Releasing](RELEASING.md)), then:

```bash
packaging/linux/build-deb.sh 0.30.0                       # dist/arcx_0.30.0_arm64.deb
packaging/hub/build-image.sh dist/arcx_0.30.0_arm64.deb   # dist/arcx-hub.img
```

## Setting up a hub

1. Write the image to a microSD card (Raspberry Pi Imager: *Use custom*; skip its OS customisation).
2. Put the card back in the computer. On the small `bootfs` drive, open **`arcx.txt`** and set the grown-ups PIN (4 to 8 numbers), for example `ARCX_ADMIN_PIN=2580`. Optionally set a teachers' PIN, and the Wi-Fi's name (`ARCX_WIFI_NAME`, default `ARCx`) and password (`ARCX_WIFI_PASSWORD`, 8 to 63 characters). With no password the Wi-Fi is open: anyone nearby can join, but grown-ups' screens still need the PIN and each child's card their pictures.
   - Left empty, the hub picks a 6-number PIN on its first start and writes it at the end of `arcx.txt`. To read it, switch the hub off, put the card in a computer and open `arcx.txt` again.
3. Put the card in the Pi and plug in power. No network cable is needed.
4. **First start takes a few minutes.** The hub grows its data partition to fill the card and encrypts it ([Child safety](CHILD_SAFETY.md)). Later starts are quick.
5. On a phone or tablet, join the hub's Wi-Fi. The phone says the network needs signing in and opens ARCx: tap the notification if it doesn't open by itself. For the full browser (the app kept on the phone, home practice), open `http://10.42.0.1` in Chrome. Phones may say the Wi-Fi "has no internet": choose to stay connected.
   - With a cable to the school's network as well, phones on that network open `http://arcx.local`.

## What's on it

- **System:** Raspberry Pi OS Lite (64-bit, bookworm), from a pinned pi-gen release.
- **ARCx:** the arm64 Linux package, run by `arcx.service` as its own user, on port 80.
- **Wi-Fi:** `arcx-hotspot.service` starts the hub's own Wi-Fi with NetworkManager: the hub is `10.42.0.1` and hands out addresses. Every name looked up there leads to the hub (`arcx-captive.conf`), and the tutor redirects requests for other sites to itself (`ARCX_CAPTIVE_URL`), which phones show as the sign-in page. The country is set to Kenya (`WPA_COUNTRY=KE`) for the radio rules.
- **Data partition:** the database and keys sit on the encrypted data partition, mounted at `/var/lib/arcx` (`arcx-data.service`, PR-27).
- **No AI helper yet:** Ollama needs the internet to install and to fetch its model. Lessons, hints and placement work without it.
- **No login:** the `arcx-admin` account is locked and SSH is off. To change settings, edit `arcx.txt` on the card.
- **Read-only system:** changes to the system are kept in memory and gone at the next start (`overlayroot`), so pulling the power can't damage it. Only the data partition (learners' progress) and the boot partition (`arcx.txt`) are written. **To change a setting**, edit `arcx.txt` and restart the hub.
- **Watchdog:** if the whole system hangs, the Pi's hardware watchdog restarts it. If the tutor stops answering for 3 minutes, it is restarted (`arcx-tick.timer`); if it crashes, systemd restarts it at once.
- **Clock:** lessons need real days (mastery needs right answers on two of them). A hub with no internet keeps time only while powered, unless the Pi 5 has its **RTC battery** (the official one plugs into the board's `BAT` connector): fit one. Without it, the hub saves the time every minute on the data partition and starts from there, so the clock never goes backwards but loses the hours the hub was off.
- **Root file system stays small:** Raspberry Pi OS normally grows the system partition on first start. This image turns that off, because it would wait for a key press with the data partition after it. The data partition grows instead.

The pieces are in `packaging/hub/`. `test-image-tools.sh` checks the parts that need no root, and `test-data-crypt.sh` checks the encrypted partition (root).
