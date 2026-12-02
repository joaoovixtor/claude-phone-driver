#!/usr/bin/env python3
"""Send one action to an Android (adb) or iPhone (idb) device.

Claude looks at the screenshots and decides; this script only sends the action.
It starts no server and never uses a shell (argv lists only).

  python phone.py devices
  python phone.py [-p android|ios] [-d DEVICE] screenshot OUT.png [--max-width N]
  python phone.py [-p ...] [-d ...] size
  python phone.py [-p ...] [-d ...] tap X Y
  python phone.py [-p ...] [-d ...] swipe X1 Y1 X2 Y2 [--ms 300]
  python phone.py [-p ...] [-d ...] text "TEXT"
  python phone.py [-p ...] [-d ...] key home|back|enter|recents|lock|siri
  python phone.py [-p ...] [-d ...] launch PACKAGE_OR_BUNDLE_ID
  python phone.py [-p ...] [-d ...] ui-tree
  add --dry-run to print the commands instead of running them
"""
import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

LOG = Path.home() / ".claude" / "phone-driver" / "actions.jsonl"

ANDROID_KEYS = {
    "home": "KEYCODE_HOME",
    "back": "KEYCODE_BACK",
    "enter": "KEYCODE_ENTER",
    "recents": "KEYCODE_APP_SWITCH",
    "lock": "KEYCODE_POWER",
}
IOS_BUTTONS = {"home": "HOME", "lock": "LOCK", "siri": "SIRI"}
# Characters the device shell would interpret. Space is handled separately (%s).
SHELL_SPECIAL = set("\"'\\$`!&|;()<>*?[]{}~#^")
ID_RE = re.compile(r"^[A-Za-z0-9_.-]+$")


class PhoneError(Exception):
    pass


def android_text(text: str) -> str:
    """Encode text for `adb shell input text`. It has no Unicode support."""
    if not text.isascii():
        raise PhoneError("input text only types ASCII; accents/emoji would be garbled. "
                         "Rephrase without accents or paste the text in the app.")
    if any(ord(c) < 32 for c in text):
        raise PhoneError("text contains control characters (newline/tab); send them as key actions")
    out = []
    for ch in text:
        if ch == " ":
            out.append("%s")  # input text turns %s into a space
        elif ch in SHELL_SPECIAL:
            out.append("\\" + ch)
        else:
            out.append(ch)
    return "".join(out)


def check_point(x: int, y: int) -> None:
    if x < 0 or y < 0:
        raise PhoneError(f"coordinates must be >= 0, got ({x}, {y})")


def plan(platform: str, device, cmd: str, a) -> list:
    """Return the argv lists for a simple command (no shell, no file output)."""
    if platform == "android":
        adb = ["adb"] + (["-s", device] if device else [])
        if cmd == "devices":
            return [["adb", "devices", "-l"]]
        if cmd == "size":
            return [adb + ["shell", "wm", "size"]]
        if cmd == "tap":
            check_point(a.x, a.y)
            return [adb + ["shell", "input", "tap", str(a.x), str(a.y)]]
        if cmd == "swipe":
            check_point(a.x1, a.y1)
            check_point(a.x2, a.y2)
            return [adb + ["shell", "input", "swipe", str(a.x1), str(a.y1),
                           str(a.x2), str(a.y2), str(a.ms)]]
        if cmd == "text":
            return [adb + ["shell", "input", "text", android_text(a.text)]]
        if cmd == "key":
            if a.name not in ANDROID_KEYS:
                raise PhoneError(f"unknown key {a.name!r}; use one of {sorted(ANDROID_KEYS)}")
            return [adb + ["shell", "input", "keyevent", ANDROID_KEYS[a.name]]]
        if cmd == "launch":
            if not ID_RE.match(a.app):
                raise PhoneError("package name has invalid characters")
            return [adb + ["shell", "monkey", "-p", a.app,
                           "-c", "android.intent.category.LAUNCHER", "1"]]
        if cmd == "ui-tree":
            return [adb + ["shell", "uiautomator", "dump", "/sdcard/pd-ui.xml"],
                    adb + ["exec-out", "cat", "/sdcard/pd-ui.xml"]]
    if platform == "ios":
        udid = ["--udid", device] if device else []
        if cmd == "devices":
            return [["idb", "list-targets"]]
        if cmd == "size":
            raise PhoneError("iOS has no size command; use the screenshot's pixel size, "
                             "or ui-tree frames (points) for taps")
        if cmd == "tap":
            check_point(a.x, a.y)
            return [["idb", "ui", "tap", str(a.x), str(a.y)] + udid]
        if cmd == "swipe":
            check_point(a.x1, a.y1)
            check_point(a.x2, a.y2)
            return [["idb", "ui", "swipe", str(a.x1), str(a.y1), str(a.x2), str(a.y2),
                     "--duration", str(a.ms / 1000)] + udid]
        if cmd == "text":
            return [["idb", "ui", "text", a.text] + udid]
        if cmd == "key":
            if a.name not in IOS_BUTTONS:
                raise PhoneError("iPhone has no '%s' button; find the on-screen button with "
                                 "ui-tree and tap it" % a.name)
            return [["idb", "ui", "button", IOS_BUTTONS[a.name]] + udid]
        if cmd == "launch":
            if not ID_RE.match(a.app):
                raise PhoneError("bundle id has invalid characters")
            return [["idb", "launch", a.app] + udid]
        if cmd == "ui-tree":
            return [["idb", "ui", "describe-all"] + udid]
    raise PhoneError(f"command {cmd!r} is not supported on {platform}")


def run_argv(argv: list, dry: bool, timeout: int = 60) -> bytes:
    if dry:
        print(json.dumps(argv))
        return b""
    try:
        r = subprocess.run(argv, capture_output=True, timeout=timeout)
    except FileNotFoundError:
        raise PhoneError(f"{argv[0]} not found on PATH")
    if r.returncode != 0:
        err = r.stderr.decode(errors="replace").strip()
        raise PhoneError(f"{' '.join(argv[:3])} failed: {err or 'exit ' + str(r.returncode)}")
    return r.stdout


def log_action(platform: str, cmd: str, a) -> None:
    # Typed text is logged only by length, so passwords do not end up in the log.
    entry = {"t": time.strftime("%Y-%m-%dT%H:%M:%S"), "platform": platform, "cmd": cmd}
    for k, v in vars(a).items():
        if k in ("cmd", "platform", "device", "dry_run"):
            continue
        entry[k] = f"<{len(v)} chars>" if k == "text" else v
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def do_screenshot(platform, device, a) -> None:
    out = Path(a.out)
    if platform == "android":
        adb = ["adb"] + (["-s", device] if device else [])
        data = run_argv(adb + ["exec-out", "screencap", "-p"], a.dry_run)
        if not a.dry_run:
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(data)
    else:
        udid = ["--udid", device] if device else []
        run_argv(["idb", "screenshot", str(out)] + udid, a.dry_run)
    if a.dry_run or not a.max_width:
        return
    try:
        from PIL import Image
    except ImportError:
        print("Pillow not installed; screenshot kept at full size")
        return
    img = Image.open(out).convert("RGB")
    if img.width > a.max_width:
        h = round(img.height * a.max_width / img.width)
        img = img.resize((a.max_width, h))
        img.save(out)
    print(f"screenshot {out} {img.width}x{img.height}")


def main(argv=None) -> int:
    # --dry-run is accepted before or after the subcommand; SUPPRESS keeps the later default from overriding it.
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--dry-run", action="store_true", default=argparse.SUPPRESS,
                        help="print the commands instead of running them")
    p = argparse.ArgumentParser(description="Drive an Android or iPhone device.", parents=[common])
    p.add_argument("-p", "--platform", choices=["android", "ios"], default="android")
    p.add_argument("-d", "--device", help="adb serial or iOS UDID (needed when several are connected)")
    sub = p.add_subparsers(dest="cmd", required=True)

    def sp(name):
        return sub.add_parser(name, parents=[common])

    sp("devices")
    sp("size")
    sp("ui-tree")
    s = sp("screenshot")
    s.add_argument("out")
    s.add_argument("--max-width", type=int, default=1080)
    t = sp("tap")
    t.add_argument("x", type=int)
    t.add_argument("y", type=int)
    w = sp("swipe")
    for name in ("x1", "y1", "x2", "y2"):
        w.add_argument(name, type=int)
    w.add_argument("--ms", type=int, default=300)
    x = sp("text")
    x.add_argument("text")
    k = sp("key")
    k.add_argument("name")
    la = sp("launch")
    la.add_argument("app")

    a = p.parse_args(argv)
    a.dry_run = getattr(a, "dry_run", False)
    try:
        if a.cmd == "screenshot":
            do_screenshot(a.platform, a.device, a)
        else:
            steps = plan(a.platform, a.device, a.cmd, a)
            for i, argv_list in enumerate(steps):
                data = run_argv(argv_list, a.dry_run)
                # Only the last step's stdout is the result (ui-tree's first step prints a status line).
                if i == len(steps) - 1 and not a.dry_run and data:
                    sys.stdout.write(data.decode("utf-8", errors="replace"))
        if not a.dry_run and a.cmd not in ("devices", "size", "ui-tree"):
            log_action(a.platform, a.cmd, a)
    except PhoneError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
