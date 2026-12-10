"""Both Screens helper: build, register (into a temp folder, registry untouched) and talk to it like the browser does."""
import json
import os
import struct
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core import both_screens as bs  # noqa: E402

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows only")


def ask(exe, msg):
    body = json.dumps(msg).encode()
    out = subprocess.run([str(exe)], input=struct.pack("<I", len(body)) + body, capture_output=True, timeout=15).stdout
    n = struct.unpack("<I", out[:4])[0]
    return json.loads(out[4:4 + n])


def test_extension_id_matches_manifest_key():
    eid = bs.extension_id(ROOT / "extension" / "manifest.json")
    assert len(eid) == 32 and set(eid) <= set("abcdefghijklmnop")


def test_setup_builds_and_writes_host_manifest(tmp_path):
    r = bs.setup(target=tmp_path, registry=False)
    assert r["ok"], r
    host = json.loads((tmp_path / f"{bs.NAME}.json").read_text(encoding="utf-8"))
    assert host["name"] == bs.NAME and Path(host["path"]).exists()
    assert host["allowed_origins"] == [f"chrome-extension://{bs.extension_id(ROOT / 'extension' / 'manifest.json')}/"]
    # second run reuses the built helper
    mtime = (tmp_path / "BothScreens.exe").stat().st_mtime
    assert bs.setup(target=tmp_path, registry=False)["ok"] and (tmp_path / "BothScreens.exe").stat().st_mtime == mtime


def test_helper_answers_like_chrome_expects(tmp_path):
    bs.setup(target=tmp_path, registry=False)
    exe = tmp_path / "BothScreens.exe"
    r = ask(exe, {"cmd": "ping"})
    assert r["ok"] and r["screens"] >= 1 and r["w"] > 0 and isinstance(r["cuts"], list)
    assert len(r["cuts"]) == r["screens"] - 1 or r["screens"] > 2
    # no fullscreen browser window started it -> a clear no, after its 4 s wait
    assert ask(exe, {"cmd": "both"}) == {"ok": False, "error": "no-fullscreen-window"}
