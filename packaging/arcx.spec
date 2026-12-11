# PyInstaller recipe: bundles the tutor (Python, the backend, the built web app,
# skills and prompts) into one folder, `dist/arcx/`, that runs without Python.
#
# Build from the repository root, after `npm run build` in frontend/:
#   cd backend && uv run --group packaging pyinstaller ../packaging/arcx.spec \
#       --distpath ../dist --workpath ../build
# `make package-linux` does all of this. See docs/RELEASING.md.
#
# The bundle keeps the backend's folder layout, so code that finds files next to
# itself (services/skill_map.py, services/prompts.py) works unchanged.

from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = Path(SPECPATH).parent  # noqa: F821 (SPECPATH is set by PyInstaller)
BACKEND = ROOT / "backend"
DIST = ROOT / "frontend" / "dist"

if not (DIST / "index.html").is_file():
    raise SystemExit("Build the web app first: cd frontend && npm run build")

a = Analysis(  # noqa: F821
    [str(BACKEND / "launcher.py")],
    pathex=[str(BACKEND)],
    datas=[
        (str(BACKEND / "skills"), "skills"),
        (str(BACKEND / "misconceptions"), "misconceptions"),
        (str(BACKEND / "assessment"), "assessment"),
        # Public keys trusted to sign .arcxpack packs (services/pack_format.py).
        (str(BACKEND / "packs"), "packs"),
        # The county's public key that exports are encrypted to (services/exports.py).
        (str(BACKEND / "exports"), "exports"),
        (str(BACKEND / "prompts"), "prompts"),
        (str(BACKEND / "locales"), "locales"),
        # The evaluation set, for `arcx --benchmark` (eval/benchmark.py).
        (str(BACKEND / "eval" / "cases.yaml"), "eval"),
        (str(DIST), "frontend/dist"),
        # Time zones for the mastery rule's "different days" (Windows has no system copy).
        *collect_data_files("tzdata"),
    ],
    # The app is imported inside launcher.main(), after the data paths are set.
    # Uvicorn picks its event loop and protocols by name at run time.
    hiddenimports=[
        "main",
        "eval.benchmark",
        *collect_submodules("uvicorn"),
        # PyNaCl's compiled module loads cffi's backend by name (packs and exports).
        "_cffi_backend",
    ],
    excludes=["pytest", "ruff", "tkinter"],
)
pyz = PYZ(a.pure)  # noqa: F821
exe = EXE(  # noqa: F821
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="arcx",
    icon=str(ROOT / "packaging" / "icons" / "arcx.ico"),
    # A window shows the tutor is running and how to stop it (close the window).
    console=True,
)
coll = COLLECT(exe, a.binaries, a.datas, name="arcx")  # noqa: F821
