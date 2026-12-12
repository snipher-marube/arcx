# Releasing

How to build the installers and publish a new version. This is for maintainers. Users install with [INSTALL.md](INSTALL.md).

## What a release is

A GitHub Release with two installers, both built by the [Release workflow](https://github.com/snipher-marube/arcx/blob/main/.github/workflows/release.yml):

| File | For | Built with |
| --- | --- | --- |
| `ARCxSetup-<version>.exe` | Windows 10/11, 64-bit | PyInstaller + [Inno Setup](https://jrsoftware.org/isinfo.php) ([`packaging/windows/arcx.iss`](https://github.com/snipher-marube/arcx/blob/main/packaging/windows/arcx.iss)) |
| `arcx_<version>_amd64.deb` | Ubuntu, Debian, Mint, 64-bit | PyInstaller + `dpkg-deb` ([`packaging/linux/build-deb.sh`](https://github.com/snipher-marube/arcx/blob/main/packaging/linux/build-deb.sh)) |
| `arcx-hub-<version>.img.xz` | Raspberry Pi 5 hub card image ([Hub image](HUB_IMAGE.md)) | arm64 `.deb` + pi-gen (`hub-image.yml`, called by the release) |

Both contain the same thing: a PyInstaller bundle ([`packaging/arcx.spec`](https://github.com/snipher-marube/arcx/blob/main/packaging/arcx.spec)) of the backend, the built web app and the skill files, started by [`backend/launcher.py`](https://github.com/snipher-marube/arcx/blob/main/backend/launcher.py). Neither contains Ollama or the model:

- The installer installs **Ollama** if it's missing (Windows: downloads `OllamaSetup.exe`; Linux: the `postinst` script runs Ollama's `install.sh`). A failure doesn't stop the install.
- The launcher downloads the **model** (`OLLAMA_MODEL`) on first start, in the background.

The release also has a **`SHA256SUMS`** file with both installers' checksums. "Update now" in the Windows app (see INSTALL.md, "Updating") only runs an installer that matches it, so never edit a release's files by hand: publish a new version instead.

## Making a release

1. **Check `main` is green** and has everything you want in the release.
2. **Update [What's new](CHANGELOG.md):** rename "Next release" to the version, and check "Before you update" lists everything someone updating must do (new PINs, settings, anything deleted or changed).
3. **Pick the version.** We use [semantic versioning](https://semver.org): `0.x.y` while the project is young. Bump the minor number (`0.2.0`) for new features and the patch number (`0.1.1`) for fixes only.
4. **Bump it** in `backend/pyproject.toml` (`version = "..."`) and `backend/version.py` (a test checks they match), and run `cd backend && uv lock` so `uv.lock` matches. Open a small PR (`chore: release 0.2.0`) and merge it. This PR also runs the Release workflow's build-and-install checks, without publishing.
5. **Tag the merge commit** and push the tag:

   ```bash
   git checkout main && git pull
   git tag -a v0.2.0 -m "ARCx 0.2.0"
   git push origin v0.2.0
   ```

   The workflow refuses a tag that doesn't match `pyproject.toml`, so a typo fails early instead of publishing a wrong version.
6. **Watch the run:** `gh run watch` or the Actions tab. It builds both installers, installs each one on a clean runner and checks that the tutor starts, builds the Raspberry Pi 5 hub image, then publishes the release. This usually takes 15 to 25 minutes (the image takes longest).
7. **Edit the release notes.** `--generate-notes` lists the merged PRs only. Add the install steps for users at the top (copy them from the [v0.1.0 notes](https://github.com/snipher-marube/arcx/releases/tag/v0.1.0) and change the file names), plus the "What's new" section for this version from [CHANGELOG.md](CHANGELOG.md), "Before you update" first:

   ```bash
   gh release edit v0.2.0 --notes-file notes.md
   ```

8. **Try it** on a real Windows computer and a real Linux one if you can: download from the release page, install, do a lesson. CI checks the tutor starts, not that a person can use it.

## If something goes wrong

- **The workflow failed before `publish`:** nothing was published. Fix the problem in a PR, delete the tag and tag the new merge commit:

  ```bash
  git push --delete origin v0.2.0 && git tag -d v0.2.0
  ```

- **A bad release was published:** don't replace its files, because people may already have them. Fix it in a PR and release the next patch version (`0.2.1`). If the release is harmful, mark it as a pre-release or delete it (`gh release delete v0.2.0`), and say why in the next release's notes.
- **Windows logs:** if the Windows job fails, its `install.log`, `tutor.log` and `tutor.err` are kept as the `windows-logs` artifact of the run.

## Building locally

You don't need this to release, but it helps when you change packaging. Pull requests that touch `packaging/`, `backend/launcher.py`, `backend/pyproject.toml`, `backend/uv.lock` or the workflow also build and test both installers in CI, and you can start the workflow by hand from the Actions tab (**Run workflow**). Neither publishes anything.

**Linux .deb** (needs `fakeroot` and `dpkg-deb`):

```bash
make package-linux                     # version from pyproject.toml
VERSION=0.2.0 make package-linux       # or choose one
sudo ARCX_SKIP_OLLAMA=1 apt install ./dist/arcx_*_amd64.deb
```

A `.deb` built on a new distribution may not run on older ones, because it needs the C library of the system it was built on. That's why releases are built on the oldest supported Ubuntu runner (`ubuntu-22.04`). Use local builds for testing only.

**Windows .exe** (in PowerShell, with [Inno Setup 6](https://jrsoftware.org/isdl.php) installed and `iscc` on the `PATH`):

```powershell
cd frontend; npm ci; npm run build; cd ..\backend
uv sync --group packaging
uv run pyinstaller ..\packaging\arcx.spec --distpath ..\dist --workpath ..\build --noconfirm
cd ..
iscc /DAppVersion=0.2.0 packaging\windows\arcx.iss   # -> dist\ARCxSetup-0.2.0.exe
```

**Just the launcher**, from a checkout (no packaging):

```bash
cd frontend && npm run build && cd ../backend
uv run python launcher.py
```

## Installer switches for testing

| Switch | Where | What it does |
| --- | --- | --- |
| `/VERYSILENT /SUPPRESSMSGBOXES` | Windows installer | Installs with no windows, and doesn't start the tutor |
| `/SKIPOLLAMA=1` | Windows installer | Doesn't install Ollama |
| `/LOG=install.log` | Windows installer | Writes a log |
| `ARCX_SKIP_OLLAMA=1` | `.deb` (`sudo ARCX_SKIP_OLLAMA=1 apt install ...`) | Doesn't install Ollama |
| `ARCX_PORT` | Launcher | The port to use (default 8765) |
| `ARCX_HOST` | Launcher | `0.0.0.0` lets other devices connect (hub mode); needs `ARCX_ADMIN_PIN` |
| `BROWSER=true` (Linux), `BROWSER='cmd /c exit'` (Windows) | Launcher | Doesn't open a browser |

## Good to know

- **The Windows installer isn't signed**, so SmartScreen warns users ("Windows protected your PC"). Signing needs a code-signing certificate, which costs money every year. Until we have one, INSTALL.md and the release notes explain "More info → Run anyway".
- **The `.deb` can't start the tutor after installing**, because `apt` runs as root. Users open it from the app menu. The Windows installer starts it.
- **Learner data lives outside the app folder** (`%LOCALAPPDATA%\ARCx`, `~/.local/share/arcx`), so updates and uninstalls never touch it. If you ever change the database format, the new version must upgrade old files, because users install over the old version.
- **On Windows, `Start-Process -Wait` waits for child processes too.** The Ollama installer starts the Ollama app, which keeps running, so the workflow uses `-PassThru` and `WaitForExit()` to wait for the installer alone.
