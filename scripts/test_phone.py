"""Self-check for phone.py. Run: python test_phone.py (no device needed)."""
import argparse
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import phone  # noqa: E402


def ns(**kw):
    return argparse.Namespace(**kw)


def expect_error(fn, fragment):
    try:
        fn()
    except phone.PhoneError as e:
        assert fragment in str(e), f"wrong message: {e}"
        return
    raise AssertionError(f"expected PhoneError containing {fragment!r}")


def test_text_escapes_spaces_and_shell_chars():
    # Space becomes %s; characters the device shell would expand are backslash-escaped.
    assert phone.android_text("oi tudo?") == "oi%studo\\?"
    assert phone.android_text("a'b$(x)") == "a\\'b\\$\\(x\\)"


def test_text_rejects_non_ascii_and_newlines():
    expect_error(lambda: phone.android_text("olá"), "ASCII")
    expect_error(lambda: phone.android_text("a\nb"), "control characters")


def test_android_tap_has_no_shell_and_right_argv():
    argv = phone.plan("android", None, "tap", ns(x=10, y=20))
    assert argv == [["adb", "shell", "input", "tap", "10", "20"]]


def test_android_device_serial_is_passed_as_separate_arg():
    argv = phone.plan("android", "EMU123", "tap", ns(x=1, y=2))
    assert argv == [["adb", "-s", "EMU123", "shell", "input", "tap", "1", "2"]]


def test_negative_coordinates_rejected():
    expect_error(lambda: phone.plan("android", None, "tap", ns(x=-1, y=2)), ">= 0")


def test_ios_back_button_rejected():
    expect_error(lambda: phone.plan("ios", None, "key", ns(name="back")), "no 'back' button")


def test_ios_home_button_maps_to_idb():
    argv = phone.plan("ios", "UDID-1", "key", ns(name="home"))
    assert argv == [["idb", "ui", "button", "HOME", "--udid", "UDID-1"]]


def test_launch_rejects_injection_attempt():
    expect_error(lambda: phone.plan("android", None, "launch", ns(app="com.x; rm -rf /")),
                 "invalid characters")


def test_dry_run_returns_zero_and_runs_nothing():
    assert phone.main(["--dry-run", "-p", "android", "tap", "5", "6"]) == 0


if __name__ == "__main__":
    tests = [v for k, v in list(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"{len(tests)} passed")
