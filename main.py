#!/usr/bin/env python3
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import console
from runner import run_otp_flow, run_xlsx_menu

_ROOT = Path(__file__).resolve().parent


def _fix_win_console() -> None:
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.kernel32.SetConsoleOutputCP(65001)
        ctypes.windll.kernel32.SetConsoleCP(65001)
    except Exception:
        pass
    os.system("")
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def _cli() -> int:
    p = argparse.ArgumentParser(description="MasiApp OTP sender")
    p.add_argument("-n", "--number", type=str, help="رقم واحد للتجربة")
    p.add_argument("-t", "--threads", type=int, default=None)
    p.add_argument("-f", "--file", type=Path, default=_ROOT / "numbers.txt")
    p.add_argument("--xlsx", type=Path, default=None, help="Excel test numbers file")
    p.add_argument(
        "--country-code",
        type=str,
        default="",
        help="Dial code e.g. 20, 92 (empty = all)",
    )
    args = p.parse_args()
    return run_otp_flow(
        threads=args.threads,
        numbers_file=args.file,
        xlsx_file=args.xlsx,
        country_code=args.country_code,
        single_number=args.number,
        interactive=False,
    )


def main() -> int:
    _fix_win_console()
    os.environ.setdefault("OXYLABS_ENABLED", "0")
    if len(sys.argv) > 1:
        return _cli()

    console.clear_screen()
    console.print_banner()
    while True:
        choice = input(f"\n{console.B}►{console.RS} ").strip()
        if choice == "1":
            run_otp_flow()
            console.pause()
            continue
        if choice == "2":
            run_xlsx_menu(_ROOT)
            console.pause()
            continue
        if choice == "0":
            console.clear_screen()
            print(f"\n{console.D}bye{console.RS}\n")
            return 0
        print(f"{console.R}choose 1, 2 or 0{console.RS}")
        console.print_banner()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        console.status_clear()
        print(f"\n{console.Y}stopped{console.RS}\n")
        raise SystemExit(130) from None