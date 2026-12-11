"""The .arcxpack format: build, sign, verify, and every way a tampered pack must fail."""

import json
import zipfile

import pytest

from services import pack_format
from services.pack_format import PackError, build, new_key, public_key, sign, verify
from tools import pack as cli

PRIVATE, PUBLIC = new_key()
OTHER_PRIVATE, OTHER_PUBLIC = new_key()


@pytest.fixture
def pack(tmp_path):
    """A signed content pack with two files."""
    source = tmp_path / "content"
    (source / "skills").mkdir(parents=True)
    (source / "skills" / "grade1.yaml").write_text("- id: count-to-20\n")
    (source / "stories.json").write_text('["Amina has 3 mangoes."]')
    out = tmp_path / "kenya-g1.arcxpack"
    build(
        source,
        out,
        pack_id="kenya-g1",
        kind="content",
        version="1.0.0",
        min_app_version="0.19.0",
        languages=["en", "sw"],
    )
    sign(out, PRIVATE)
    return out


def _rewrite(pack, change):
    """Rewrite the pack's zip with change(entries) applied: a tamperer's edit."""
    with zipfile.ZipFile(pack) as z:
        entries = {i.filename: z.read(i) for i in z.infolist()}
    change(entries)
    with zipfile.ZipFile(pack, "w") as z:
        for name, data in entries.items():
            z.writestr(name, data)


def test_a_signed_pack_verifies(pack):
    m = verify(pack, [PUBLIC])
    assert (m.id, m.kind, m.version, m.languages) == ("kenya-g1", "content", "1.0.0", ("en", "sw"))
    assert set(m.files) == {"skills/grade1.yaml", "stories.json"}
    assert len(m.files["stories.json"]["sha256"]) == 64


def test_any_trusted_key_will_do(pack):
    assert verify(pack, [OTHER_PUBLIC, PUBLIC]).id == "kenya-g1"


def test_the_public_key_comes_from_the_private_one():
    assert public_key(PRIVATE) == PUBLIC


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        (lambda e: e.update({"payload/stories.json": b'["Changed."]'}), "stories.json"),
        (lambda e: e.update({"payload/extra.txt": b"x"}), "don't match its manifest"),
        (lambda e: e.pop("payload/stories.json"), "don't match its manifest"),
        (lambda e: e.update({"other/x.txt": b"x"}), "outside payload"),
        (
            lambda e: e.update(
                {"manifest.json": e["manifest.json"].replace(b'"1.0.0"', b'"9.0.0"')}
            ),
            "signature doesn't match",
        ),
        (lambda e: e.pop("manifest.sig"), "isn't signed"),
        (lambda e: e.update({"manifest.sig": b"not base64!"}), "base64"),
    ],
)
def test_a_tampered_pack_fails(pack, change, problem):
    _rewrite(pack, change)
    with pytest.raises(PackError, match=problem):
        verify(pack, [PUBLIC])


def test_a_file_changed_to_the_same_size_still_fails(pack):
    _rewrite(pack, lambda e: e.update({"payload/stories.json": b'["Amina has 9 mangoes."]'}))
    with pytest.raises(PackError, match="stories.json was changed"):
        verify(pack, [PUBLIC])


def test_a_pack_signed_by_someone_else_fails(pack):
    sign(pack, OTHER_PRIVATE)
    with pytest.raises(PackError, match="signature doesn't match"):
        verify(pack, [PUBLIC])


def test_a_re_signed_manifest_with_wrong_hashes_still_fails(pack):
    """Even with the right key, files must match the manifest."""

    def wrong_hash(entries):
        manifest = json.loads(entries["manifest.json"])
        manifest["files"]["stories.json"]["sha256"] = "0" * 64
        entries["manifest.json"] = json.dumps(manifest).encode()

    _rewrite(pack, wrong_hash)
    sign(pack, PRIVATE)
    with pytest.raises(PackError, match="stories.json was changed"):
        verify(pack, [PUBLIC])


def test_no_trusted_keys_or_not_a_zip_fails(pack, tmp_path):
    with pytest.raises(PackError, match="trusts no pack keys"):
        verify(pack, [])
    junk = tmp_path / "junk.arcxpack"
    junk.write_bytes(b"not a zip")
    with pytest.raises(PackError, match="Not a pack"):
        verify(junk, [PUBLIC])


@pytest.mark.parametrize("name", ["../evil.py", "/etc/passwd", "a\\b.txt", "C:x", "a/../../b"])
def test_unsafe_paths_are_refused(name):
    manifest = {
        "format": 1,
        "id": "x-pack",
        "kind": "content",
        "version": "1.0.0",
        "min_app_version": "0.19.0",
        "languages": ["en"],
        "files": {name: {"sha256": "0" * 64, "size": 1}},
    }
    with pytest.raises(PackError, match="safe path"):
        pack_format._manifest(manifest)


@pytest.mark.parametrize(
    ("field", "value"),
    [("id", "Kenya G1"), ("kind", "video"), ("version", "1.0"), ("languages", "en")],
)
def test_bad_manifest_fields_are_refused(tmp_path, field, value):
    source = tmp_path / "c"
    source.mkdir()
    (source / "a.txt").write_text("a")
    args = {
        "pack_id": "kenya-g1",
        "kind": "content",
        "version": "1.0.0",
        "min_app_version": "0.19.0",
        "languages": ["en"],
    } | {{"id": "pack_id"}.get(field, field): value}
    with pytest.raises(PackError):
        build(source, tmp_path / "p.arcxpack", **args)


def test_the_shipped_trusted_keys_file_parses(tmp_path):
    assert isinstance(pack_format.trusted_keys(), list)
    keys = tmp_path / "keys.txt"
    keys.write_text(f"# a comment\n{PUBLIC}  # maintainer\n\n")
    assert pack_format.trusted_keys(keys) == [PUBLIC]


# --- The command-line tool ----------------------------------------------------------------


def test_the_tool_makes_a_key_builds_signs_and_verifies(tmp_path, capsys):
    key = tmp_path / "pack.key"
    assert cli.main(["keygen", "--out", str(key)]) == 0
    assert (key.stat().st_mode & 0o777) == 0o600
    public = capsys.readouterr().out.strip().splitlines()[-1]
    assert cli.main(["keygen", "--out", str(key)]) == 1  # never overwrites a key

    source = tmp_path / "audio"
    source.mkdir()
    (source / "seven.opus").write_bytes(b"\x00\x01")
    out = tmp_path / "audio-en.arcxpack"
    assert cli.main(["build", str(source), "--id", "audio-en", "--kind", "audio",
                     "--version", "1.0.0", "--min-app-version", "0.19.0",
                     "--languages", "en", "-o", str(out)]) == 0  # fmt: skip
    assert cli.main(["verify", str(out), "--public-key", public]) == 1  # not signed yet
    assert cli.main(["sign", str(out), "--key", str(key)]) == 0
    assert cli.main(["verify", str(out), "--public-key", public]) == 0
    assert "signature good" in capsys.readouterr().out
