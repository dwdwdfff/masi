#!/usr/bin/env python3
"""OTP من سطر الأوامر — login.har + http_tls."""
from __future__ import annotations

import argparse
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import console
from login_otp import send_login_otp
from runner import run_otp_flow

_print_lock = threading.Lock()


def _worker(phone: str) -> tuple[str, bool]:
    ok, _detail = send_login_otp(phone)
    if ok:
        with _print_lock:
            console.sms_done(phone)
    return phone, ok


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("numbers", nargs="*", help="أرقام")
    p.add_argument("-t", "--threads", type=int, default=10)
    p.add_argument("--file", action="store_true", help="استخدم numbers.txt عبر runner")
    args = p.parse_args()

    if args.file:
        return run_otp_flow(threads=args.threads, interactive=False)

    if not args.numbers:
        print("أدخل أرقاماً أو --file", file=sys.stderr)
        return 1

    threads = max(1, min(20, args.threads))
    console.set_sms_multiline(True)
    t0 = time.time()
    ok_list: list[str] = []

    with ThreadPoolExecutor(max_workers=threads) as ex:
        futs = [ex.submit(_worker, n) for n in args.numbers]
        for fut in as_completed(futs):
            phone, ok = fut.result()
            if ok:
                ok_list.append(phone)

    print(
        f"\n{console.G}api_ok {len(ok_list)}/{len(args.numbers)}{console.RS} "
        f"{console.D}·{console.RS} {threads}t {console.D}·{console.RS} {time.time()-t0:.1f}s"
    )
    return 0 if ok_list else 1


if __name__ == "__main__":
    raise SystemExit(main())