from __future__ import annotations

import queue
import threading
from pathlib import Path

from openpyxl import load_workbook

from phone_pool import _clean_line


def _cell_phone(val: object) -> str:
    if val is None:
        return ""
    if isinstance(val, float):
        return str(int(val))
    if isinstance(val, int):
        return str(val)
    return str(val).strip()


def normalize_country_code(raw: str) -> str:
    s = raw.strip().replace("+", "").replace(" ", "").replace("-", "")
    return "".join(c for c in s if c.isdigit())


def phone_matches_country(phone: str, country_code: str) -> bool:
    if not country_code:
        return True
    p = _clean_line(phone).lstrip("+")
    return p.startswith(country_code)


def _sent_log_path(xlsx: Path, country_code: str = "") -> Path:
    if country_code:
        stem = f"{xlsx.name}.sent.{country_code}.txt"
        return xlsx.with_name(stem)
    return xlsx.with_suffix(xlsx.suffix + ".sent.txt")


def _load_sent(path: Path) -> set[str]:
    if not path.exists():
        return set()
    out: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        p = _clean_line(line)
        if p:
            out.add(p)
    return out


def iter_xlsx_numbers(path: Path, *, country_code: str = ""):
    wb = load_workbook(path, read_only=True, data_only=True)
    try:
        ws = wb.active
        for row in ws.iter_rows(min_row=4, values_only=True):
            if not row or len(row) < 2:
                continue
            phone = _cell_phone(row[1])
            if not phone or phone.lower() == "number":
                continue
            if not phone_matches_country(phone, country_code):
                continue
            yield phone
    finally:
        wb.close()


class ExcelNumberPool:
    """أرقام من عمود Number في xlsx — لا يُعدَّل الملف؛ الناجح يُسجَّل في .sent.txt."""

    def __init__(
        self, path: Path, *, country_code: str = "", queue_size: int = 2000
    ) -> None:
        self.path = path
        self.country_code = country_code
        self.sent_log = _sent_log_path(path, country_code)
        self._lock = threading.Lock()
        self._reserved: set[str] = set()
        self._sent = _load_sent(self.sent_log)
        self._queue: queue.Queue[str | None] = queue.Queue(maxsize=queue_size)
        self._loader_done = False
        threading.Thread(target=self._loader, name="xlsx-loader", daemon=True).start()

    def _loader(self) -> None:
        try:
            for raw in iter_xlsx_numbers(self.path, country_code=self.country_code):
                p = _clean_line(raw)
                if not p:
                    continue
                with self._lock:
                    if p in self._sent or p in self._reserved:
                        continue
                self._queue.put(p)
        finally:
            self._loader_done = True

    def acquire(self) -> str | None:
        while True:
            try:
                phone = self._queue.get(timeout=0.5)
            except queue.Empty:
                if self._loader_done and self._queue.empty():
                    return None
                continue
            p = _clean_line(phone or "")
            if not p:
                return None
            with self._lock:
                if p in self._sent:
                    continue
                self._reserved.add(p)
            return p

    def release(self, phone: str) -> None:
        p = _clean_line(phone) or phone
        with self._lock:
            self._reserved.discard(p)

    def confirm_sent(self, phone: str) -> None:
        p = _clean_line(phone) or phone
        with self._lock:
            self._reserved.discard(p)
            if p in self._sent:
                return
            self._sent.add(p)
            with self.sent_log.open("a", encoding="utf-8") as f:
                f.write(p + "\n")

    def count_available(self) -> int:
        return self._queue.qsize()

    def pending_label(self) -> str:
        q = self._queue.qsize()
        if not self._loader_done:
            return f"{q}+"
        return str(q + len(self._reserved))