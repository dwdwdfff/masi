from __future__ import annotations

import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor, wait
from pathlib import Path
from typing import Protocol

import console
from excel_pool import ExcelNumberPool, normalize_country_code
from login_otp import send_login_otp
from phone_utils import normalize_phone
from phone_pool import PhonePool

_ROOT = Path(__file__).resolve().parent
NUMBERS_FILE = _ROOT / "numbers.txt"
_OTP_LOG = _ROOT / "otp_attempts.jsonl"

_stop = threading.Event()


class NumberPool(Protocol):
    def acquire(self) -> str | None: ...
    def release(self, phone: str) -> None: ...
    def confirm_sent(self, phone: str) -> None: ...
    def pending_label(self) -> str: ...


def request_stop() -> None:
    _stop.set()


def resetting() -> None:
    _stop.clear()


def stopping() -> bool:
    return _stop.is_set()


def _resolve_xlsx(name: str, base: Path) -> Path:
    p = Path(name.strip().strip('"'))
    if not p.is_absolute():
        p = base / p
    return p.resolve()


def run_otp_flow(
    *,
    threads: int | None = None,
    numbers_file: Path | None = None,
    xlsx_file: Path | None = None,
    country_code: str = "",
    single_number: str | None = None,
    interactive: bool = True,
) -> int:
    resetting()
    numbers_file = numbers_file or NUMBERS_FILE

    pool: NumberPool | None = None
    single_once: list[str] = []
    work_label = ""

    if single_number:
        single_once = [normalize_phone(single_number)]
        work_n = 1
        work_label = "1"
    elif xlsx_file is not None:
        if not xlsx_file.is_file():
            print(f"{console.R}file not found: {xlsx_file}{console.RS}")
            return 1
        cc = normalize_country_code(country_code)
        pool = ExcelNumberPool(xlsx_file, country_code=cc)
        work_n = 0
        cc_tag = f" +{cc}" if cc else ""
        work_label = f"{xlsx_file.name}{cc_tag} (stream)"
    else:
        pool = PhonePool(numbers_file)
        work_n = pool.count_available()
        if work_n == 0:
            print(f"{console.R}empty {numbers_file.name}{console.RS}")
            return 1
        work_label = str(work_n)

    if threads is None:
        if interactive:
            cap = max(1, work_n) if work_n else 12
            default_t = min(12, cap)
            threads = console.ask_int("Threads", default=default_t, lo=1, hi=20)
        else:
            threads = min(12, max(1, work_n)) if work_n else 12
    else:
        threads = max(1, min(20, threads))

    console.set_sms_multiline(True)
    if interactive:
        console.clear_screen()
        console.print_banner()

    print(
        f"\n{console.G}SMS{console.RS} {console.D}·{console.RS} {work_label} "
        f"{console.D}·{console.RS} {threads} threads "
        f"{console.D}·{console.RS} login OTP fast\n"
    )

    stats = {"ok": 0, "fail": 0}
    stats_lock = threading.Lock()
    single_lock = threading.Lock()
    t0 = time.time()

    def _status() -> None:
        left = pool.pending_label() if pool else "0"
        console.status_line(
            console.tick_spinner("sms", time.time() - t0),
            sent=str(stats["ok"]),
            left=left,
        )

    def worker(_wid: int) -> None:
        while not stopping():
            phone: str | None
            if pool is not None:
                phone = pool.acquire()
                if not phone:
                    break
            else:
                with single_lock:
                    phone = single_once.pop(0) if single_once else None
                if not phone:
                    break

            display = normalize_phone(phone)
            ok, detail = send_login_otp(phone)
            with console.PRINT_LOCK:
                with _OTP_LOG.open("a", encoding="utf-8") as f:
                    f.write(
                        json.dumps(
                            {
                                "phone": display,
                                "ok": ok,
                                "detail": detail,
                                "ts": time.time(),
                            },
                            ensure_ascii=False,
                        )
                        + "\n"
                    )

            if ok:
                if pool is not None:
                    pool.confirm_sent(phone)
                console.sms_done(display)
                with stats_lock:
                    stats["ok"] += 1
            else:
                if pool is not None:
                    pool.release(phone)
                with stats_lock:
                    stats["fail"] += 1

            _status()

    interrupted = False
    ex: ThreadPoolExecutor | None = None
    try:
        ex = ThreadPoolExecutor(max_workers=threads)
        futs = [ex.submit(worker, i) for i in range(threads)]
        wait(futs)
    except KeyboardInterrupt:
        interrupted = True
        request_stop()
        if ex:
            ex.shutdown(wait=False, cancel_futures=True)
    finally:
        if ex and not interrupted:
            ex.shutdown(wait=True)

    console.status_clear()
    elapsed = time.time() - t0
    if interrupted:
        print(f"\n{console.Y}stopped{console.RS}\n")
        return 130

    print(
        f"\n{console.G}done {elapsed:.1f}s{console.RS} {console.D}|{console.RS} "
        f"api_ok {stats['ok']}\n"
        f"{console.D}log:{console.RS} {_OTP_LOG.name}\n"
    )
    return 0 if stats["ok"] else 1


def run_xlsx_menu(base: Path | None = None) -> int:
    base = base or _ROOT
    name = console.ask_str("Excel file name", default="")
    if not name:
        print(f"{console.R}no file name{console.RS}")
        return 1
    path = _resolve_xlsx(name, base)
    cc_raw = console.ask_str("Country code (Enter = all)", default="")
    cc = normalize_country_code(cc_raw)
    if cc:
        print(f"{console.D}filter:{console.RS} +{cc}")
    else:
        print(f"{console.D}filter:{console.RS} all countries")
    return run_otp_flow(xlsx_file=path, country_code=cc, interactive=True)