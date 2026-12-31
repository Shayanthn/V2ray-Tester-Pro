import base64
import binascii
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


MAX_IMPORT_BYTES = 4 * 1024 * 1024
URI_PATTERN = re.compile(
    r"(?:vmess|vless|trojan|ss|ssr|tuic|hysteria2)://[^\s<>\"']+",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ImportReport:
    uris: tuple[str, ...]
    duplicates: int
    skipped_lines: int
    decoded_base64: bool


class ConfigImporter:
    """Extract proxy URIs from local text and subscription exports."""

    def __init__(self, max_bytes: int = MAX_IMPORT_BYTES):
        if max_bytes <= 0:
            raise ValueError("max_bytes must be positive")
        self.max_bytes = max_bytes

    def parse_file(self, path: str | Path) -> ImportReport:
        """Read and parse a bounded UTF-8 text file."""
        file_path = Path(path)
        if file_path.stat().st_size > self.max_bytes:
            raise ValueError(f"Import file exceeds the {self.max_bytes}-byte limit.")
        with file_path.open("rb") as source:
            content = source.read(self.max_bytes + 1)
        if len(content) > self.max_bytes:
            raise ValueError(f"Import file exceeds the {self.max_bytes}-byte limit.")
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise ValueError("Import file must be UTF-8 text.") from error
        return self.parse_text(text)

    def parse_text(self, text: str) -> ImportReport:
        """Extract unique supported proxy URIs and report skipped input lines."""
        if not isinstance(text, str):
            raise TypeError("Import content must be text.")
        if len(text.encode("utf-8")) > self.max_bytes:
            raise ValueError(f"Import content exceeds the {self.max_bytes}-byte limit.")

        text = text.lstrip("\ufeff")
        candidates, decoded_base64 = self._decode_subscription(text)
        if not candidates:
            return ImportReport((), 0, self._count_candidate_lines(text), decoded_base64)

        uris = []
        seen = set()
        duplicates = 0
        for candidate in candidates:
            normalized = candidate.rstrip(".,;")
            if normalized in seen:
                duplicates += 1
                continue
            seen.add(normalized)
            uris.append(normalized)

        skipped_lines = max(0, self._count_candidate_lines(text) - len(uris) - duplicates)
        return ImportReport(tuple(uris), duplicates, skipped_lines, decoded_base64)

    def _decode_subscription(self, text: str) -> tuple[list[str], bool]:
        candidates, found = self._extract_uris(text), False
        if candidates:
            return candidates, found

        payload = "".join(text.split())
        if not payload:
            return [], found

        for _ in range(2):
            try:
                encoded = payload.encode("ascii")
                padding = b"=" * (-len(encoded) % 4)
                decoded = base64.b64decode(
                    encoded + padding, altchars=b"-_", validate=True
                ).decode("utf-8-sig")
            except (UnicodeEncodeError, UnicodeDecodeError, binascii.Error, ValueError):
                break
            found = True
            candidates = self._extract_uris(decoded)
            if candidates:
                return candidates, found
            payload = "".join(decoded.split())
        return [], found

    @staticmethod
    def _extract_uris(text: str) -> list[str]:
        candidates = []
        try:
            payload = json.loads(text)
        except json.JSONDecodeError:
            payload = None

        if isinstance(payload, list):
            candidates.extend(item for item in payload if isinstance(item, str))
        elif isinstance(payload, dict):
            for key in ("uris", "configs", "nodes"):
                value = payload.get(key)
                if isinstance(value, list):
                    candidates.extend(item for item in value if isinstance(item, str))
            if candidates:
                return candidates

        candidates.extend(URI_PATTERN.findall(text))
        return candidates

    @staticmethod
    def _count_candidate_lines(text: str) -> int:
        return sum(
            1
            for line in text.splitlines()
            if line.strip() and not line.lstrip().startswith(("#", "//"))
        )

    @staticmethod
    def unique_uris(uris: Iterable[str]) -> tuple[str, ...]:
        """Return unique strings in their original order."""
        return tuple(dict.fromkeys(uri for uri in uris if isinstance(uri, str)))
