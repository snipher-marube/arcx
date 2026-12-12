# Hub image (Raspberry Pi 5)

A card image that turns a Raspberry Pi 5 into a school hub with no keyboard or screen (PR-30). **Not yet tested on a real Pi**: until it is, treat it as a preview.

**Status:** 30a, the image itself, is done. The Wi-Fi hotspot and captive portal (30b) and the read-only system with watchdog (30c) are still to come. Until 30b, the Pi joins the school's network by cable, and phones on that network open `http://arcx.local`.

## Getting an image

- **From GitHub:** Actions → **Hub image** → the latest run → artifact `arcx-hub-image` (kept 7 days), or **Run workflow** for a new one.
- **Build it yourself** on an arm64 Linux machine with Docker: build the web app and the bundle as for the Linux package ([Releasing](RELEASING.md)), then:

```bash
packaging/linux/build-deb.sh 0.30.0                       # dist/arcx_0.30.0_arm64.deb
packaging/hub/build-image.sh dist/arcx_0.30.0_arm64.deb   # dist/arcx-hub.img
```

## Setting up a hub

1. Write the image to a microSD card (Raspberry Pi Imager: *Use custom*; skip its OS customisation).
2. Put the card back in the computer. On the small `bootfs` drive, open **`arcx.txt`** and set the grown-ups PIN (4 to 8 numbers), for example `ARCX_ADMIN_PIN=2580`. Optionally set a teachers' PIN too.
   - Left empty, the hub picks a 6-number PIN on its first start and writes it at the end of `arcx.txt`. To read it, switch the hub off, put the card in a computer and open `arcx.txt` again.
3. Put the card in the Pi, plug in a network cable and power.
4. **First start takes a few minutes.** The hub grows its data partition to fill the card and encrypts it ([Child safety](CHILD_SAFETY.md)). Later starts are quick.
5. On a phone or tablet on the same network, open `http://arcx.local`. Some Android phones don't know `.local` names: use the Pi's address from the router instead.

## What's on it

- **System:** Raspberry Pi OS Lite (64-bit, bookworm), from a pinned pi-gen release.
- **ARCx:** the arm64 Linux package, run by `arcx.service` as its own user, on port 80.
- **Data partition:** the database and keys sit on the encrypted data partition, mounted at `/var/lib/arcx` (`arcx-data.service`, PR-27).
- **No AI helper yet:** Ollama needs the internet to install and to fetch its model. Lessons, hints and placement work without it.
- **No login:** the `arcx-admin` account is locked and SSH is off. To change settings, edit `arcx.txt` on the card.
- **Root file system stays small:** Raspberry Pi OS normally grows the system partition on first start. This image turns that off, because it would wait for a key press with the data partition after it. The data partition grows instead.

The pieces are in `packaging/hub/`. `test-image-tools.sh` checks the parts that need no root, and `test-data-crypt.sh` checks the encrypted partition (root).
