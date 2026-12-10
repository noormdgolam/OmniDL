"""Set up the Both Screens helper for the OmniDL browser extension (Windows, current user only, no admin).

The extension asks Chrome/Edge/Brave to start a tiny helper (native/BothScreens.cs) that moves the browser's
fullscreen window over all screens. This module builds the helper with the C# compiler that ships with Windows
(.NET Framework 4) and registers it for each Chromium browser under HKEY_CURRENT_USER.

    python -m core.both_screens            # set up (the OmniDL app also does this at every start)
    python -m core.both_screens --remove   # undo
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

NAME = "com.omnidl.bothscreens"
BROWSERS = {  # registry places Chromium browsers read native-messaging hosts from
    "Chrome": r"Software\Google\Chrome\NativeMessagingHosts",
    "Edge": r"Software\Microsoft\Edge\NativeMessagingHosts",
    "Brave": r"Software\BraveSoftware\Brave-Browser\NativeMessagingHosts",
    "Chromium": r"Software\Chromium\NativeMessagingHosts",
}
CSC = [Path(os.environ.get("WINDIR", r"C:\Windows")) / "Microsoft.NET" / f / "v4.0.30319" / "csc.exe" for f in ("Framework64", "Framework")]


def bundle_dir() -> Path:
    """Folder that holds extension/ and native/ (the repo, or PyInstaller's unpack folder)."""
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))


def home() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / "OmniDL"


def extension_id(manifest: Path) -> str:
    """Chrome's id for an extension whose manifest carries a "key": first 32 hex of sha256(key), a-p letters."""
    key = json.loads(manifest.read_text(encoding="utf-8"))["key"]
    return "".join(chr(ord("a") + int(c, 16)) for c in hashlib.sha256(base64.b64decode(key)).hexdigest()[:32])


def host_manifest(exe: Path, ext_id: str) -> dict:
    return {"name": NAME, "description": "OmniDL Both Screens window mover", "path": str(exe), "type": "stdio",
            "allowed_origins": [f"chrome-extension://{ext_id}/"]}


def build(src: Path, exe: Path) -> bool:
    """Compile the helper when it is missing or its source changed. False = no compiler on this PC."""
    stamp = exe.with_suffix(".sha256")   # file times are useless here: the packaged app unpacks a fresh copy each start
    digest = hashlib.sha256(src.read_bytes()).hexdigest()
    if exe.exists() and stamp.exists() and stamp.read_text(encoding="ascii").strip() == digest:
        return True
    csc = next((c for c in CSC if c.exists()), None)
    if not csc:
        return False
    exe.parent.mkdir(parents=True, exist_ok=True)
    flags = 0x08000000 if os.name == "nt" else 0  # no console window
    r = subprocess.run([str(csc), "-nologo", "-target:winexe", "-optimize", f"-out:{exe}", str(src)],
                       capture_output=True, text=True, creationflags=flags)
    if r.returncode != 0 or not exe.exists():
        return False
    stamp.write_text(digest, encoding="ascii")
    return True


def setup(root: Path | None = None, target: Path | None = None, registry: bool = True) -> dict:
    """Build + register. Returns what was done; never raises for a normal failure (the app keeps running)."""
    root, target = root or bundle_dir(), target or home()
    if os.name != "nt":
        return {"ok": False, "error": "Windows only"}
    exe = target / "BothScreens.exe"
    if not build(root / "native" / "BothScreens.cs", exe):
        return {"ok": False, "error": "no C# compiler (.NET Framework 4) on this PC"}
    host = target / f"{NAME}.json"
    host.write_text(json.dumps(host_manifest(exe, extension_id(root / "extension" / "manifest.json")), indent=1), encoding="utf-8")
    done = []
    if registry:
        import winreg
        for browser, key in BROWSERS.items():
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key + "\\" + NAME) as k:
                winreg.SetValueEx(k, None, 0, winreg.REG_SZ, str(host))
            done.append(browser)
    return {"ok": True, "exe": str(exe), "host": str(host), "browsers": done}


def remove() -> None:
    import winreg
    for key in BROWSERS.values():
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key + "\\" + NAME)
        except OSError:
            pass


if __name__ == "__main__":
    if "--remove" in sys.argv:
        remove()
        print("Both Screens helper removed")
    else:
        print(json.dumps(setup(), indent=1))
