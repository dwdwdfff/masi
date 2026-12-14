from __future__ import annotations

import os
import re
import sys
import threading
import time
import unicodedata

import colorama
from colorama import Fore, Style

colorama.init(autoreset=True)

PRINT_LOCK = threading.Lock()

B = Fore.BLUE + Style.BRIGHT
C = Fore.CYAN
G = Fore.GREEN
R = Fore.RED
W = Fore.WHITE + Style.BRIGHT
Y = Fore.YELLOW
D = Fore.LIGHTBLACK_EX
RS = Style.RESET_ALL

_spinner = ("|", "/", "-", "\\")
_sms_tls = threading.local()
_sms_multiline = False


def strip_ansi(text: str) -> str:
    return re.sub(r"\x1b\[[0-9;]*m", "", text)


def vlen(text: str) -> int:
    s = strip_ansi(text)
    return sum(2 if unicodedata.east_asian_width(c) in ("F", "W") else 1 for c in s)


def pad_v(text: str, width: int) -> str:
    return text + (" " * max(0, width - vlen(text)))


def center_line(text: str, width: int) -> str:
    cur = vlen(text)
    left = max(0, (width - cur) // 2)
    right = max(0, width - cur - left)
    return (" " * left) + text + (" " * right)


def clear_screen() -> None:
    os.system("cls" if os.name == "nt" else "clear")


def print_banner() -> None:
    box_w = 52
    inner = box_w - 2
    border = f"{B}┌{'─' * (box_w - 2)}┐{RS}"
    foot = f"{B}└{'─' * (box_w - 2)}┘{RS}"
    title = f"{W}MasiApp{RS} {D}·{RS} {C}Login OTP{RS}"
    opts = [
        f"  {B}[1]{RS} {W}Login OTP{RS} {D}(numbers.txt){RS}",
        f"  {B}[2]{RS} {W}Login OTP{RS} {D}(Excel .xlsx){RS}",
        f"  {D}[0]{RS} {D}Exit{RS}",
    ]
    print(border)
    print(f"{B}│{RS}{center_line(title, inner)}{B}│{RS}")
    print(f"{B}├{'─' * (box_w - 2)}┤{RS}")
    for o in opts:
        print(f"{B}│{RS}{pad_v(o, inner)}{B}│{RS}")
    print(foot)


def set_sms_multiline(enabled: bool) -> None:
    global _sms_multiline
    _sms_multiline = enabled


def _sms_line(phone: str, phase: str) -> str:
    if phase == "sending":
        ph, hint = Y, f"{D}(sending…){RS}"
    else:
        ph, hint = C, ""
    return f"{G}[ + ]{RS} {W}sms {D}==>{RS} {ph}{phone}{RS} {hint}"


def sms_begin(phone: str) -> None:
    line = _sms_line(phone, "sending")
    with PRINT_LOCK:
        _sms_tls.live = not _sms_multiline
        _sms_tls.phone = phone
        sys.stdout.write(f"\r\x1b[2K{line}\n")
        sys.stdout.flush()


def sms_done(phone: str) -> None:
    line = f"{G}[ + ]{RS} {W}done {D}==>{RS} {G}{phone}{RS}"
    with PRINT_LOCK:
        if _sms_multiline or not getattr(_sms_tls, "live", False):
            sys.stdout.write(f"\r\x1b[2K{line}\n")
        else:
            sys.stdout.write(f"\x1b[1A\x1b[2K\r{line}\n")
        _sms_tls.live = False
        sys.stdout.flush()


def sms_fail_line(phone: str, detail: str = "") -> None:
    extra = f" {D}({detail}){RS}" if detail else ""
    line = f"{R}[ - ]{RS} {R}failed {D}==>{RS} {Y}{phone or 'N/A'}{RS}{extra}"
    with PRINT_LOCK:
        if _sms_multiline or not getattr(_sms_tls, "live", False):
            sys.stdout.write(f"\r\x1b[2K{line}\n")
        else:
            sys.stdout.write(f"\x1b[1A\x1b[2K\r{line}\n")
        _sms_tls.live = False
        sys.stdout.flush()


def status_line(running: str, **parts: str) -> None:
    chunks = [f"{C}[ * ]{RS} {W}{running}{RS}"]
    for k, v in parts.items():
        chunks.append(f"{D}|{RS} {k}: {v}")
    with PRINT_LOCK:
        sys.stdout.write(f"\r{' '.join(chunks)}")
        sys.stdout.flush()


def status_clear() -> None:
    with PRINT_LOCK:
        sys.stdout.write(f"\r{' ' * 100}\r")
        sys.stdout.flush()


def pause(*, return_to_menu: bool = True) -> None:
    try:
        input(f"\n{D}[Enter]{RS} ")
    except EOFError:
        pass
    if return_to_menu:
        clear_screen()
        print_banner()


def ask_str(prompt: str, *, default: str = "") -> str:
    hint = f"default {default}" if default else ""
    extra = f" {D}[{hint}]:{RS}" if hint else f" {D}:{RS}"
    raw = input(f"{B}►{RS} {W}{prompt}{RS}{extra} ").strip()
    return raw or default


def ask_int(prompt: str, *, default: int, lo: int, hi: int) -> int:
    raw = input(f"{B}►{RS} {W}{prompt}{RS} {D}[{lo}-{hi}, default {default}]:{RS} ").strip()
    if not raw:
        return default
    if raw.isdigit():
        return max(lo, min(hi, int(raw)))
    return default


def tick_spinner(label: str, elapsed: float) -> str:
    ch = _spinner[int(elapsed * 8) % len(_spinner)]
    return f"{C}{ch}{RS} {label} {D}{elapsed:.1f}s{RS}"