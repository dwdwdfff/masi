from __future__ import annotations

import threading
from pathlib import Path


def _clean_line(line: str) -> str:
    p = line.strip().replace(" ", "").replace("-", "")
    if not p or p.startswith("#"):
        return ""
    return p


class PhonePool:
    """رقم واحد لكل ثريد؛ يُحذف من الملف عند نجاح الإرسال."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = threading.Lock()
        self._reserved: set[str] = set()

    def _read_lines(self) -> list[str]:
        if not self.path.exists():
            return []
        return self.path.read_text(encoding="utf-8").splitlines()

    def acquire(self) -> str | None:
        with self._lock:
            for line in self._read_lines():
                phone = _clean_line(line)
                if phone and phone not in self._reserved:
                    self._reserved.add(phone)
                    return phone
        return None

    def release(self, phone: str) -> None:
        p = _clean_line(phone) or phone
        with self._lock:
            self._reserved.discard(p)

    def confirm_sent(self, phone: str) -> None:
        p = _clean_line(phone) or phone
        with self._lock:
            self._reserved.discard(p)
            raw_lines = self._read_lines()
            kept: list[str] = []
            removed = False
            for line in raw_lines:
                if _clean_line(line) == p:
                    removed = True
                    continue
                kept.append(line)
            if removed:
                self.path.write_text(
                    "\n".join(kept).rstrip() + ("\n" if kept else ""),
                    encoding="utf-8",
                )

    def count_available(self) -> int:
        with self._lock:
            seen: set[str] = set()
            for line in self._read_lines():
                p = _clean_line(line)
                if p and p not in self._reserved:
                    seen.add(p)
            return len(seen)

    def pending_label(self) -> str:
        return str(self.count_available())