"""Guard: dokumentasi tidak boleh memuat tarif/paket lama (lihat /docs/pricing)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PRICING_URL = "https://developers.papertobillion.com/docs/pricing"

_FREE = (
    r"(gratis|free|(?<![\d.,])0\s*kredit|(?<![\d.,])0\s*credits?|免費|免费|無料|무료"
    r"|(?<![\d.,])0\s*(クレジット|크레딧|點|点))"
)
_SEP = r"[^\n;.。、，,]"
STALE: list[tuple[str, re.Pattern[str]]] = [
    ("304 gratis", re.compile(r"\b304\b" + _SEP + "{0,60}" + _FREE, re.I)),
    ("304 gratis", re.compile(_FREE + _SEP + r"{0,40}\b304\b", re.I)),
    ("304 tidak ditagih", re.compile(r"\b304\b[^\n]{0,30}(tidak dipotong|tidak ditagih|not charged|not billed)", re.I)),
    (
        "paket lama Dev/Pro",
        re.compile(
            r"\b(Dev|Pro)\s+\d|\b(paket|plan|プラン|플랜|方案|計劃|计划)\s+(Dev|Pro)\b"
            r"|\b(Dev|Pro)\s+(plan|paket|プラン|플랜|方案)",
            re.I,
        ),
    ),
    ("Rp180", re.compile(r"Rp\s?180\b")),
    ("Rp600.000 lama", re.compile(r"(?<!150\.000 · )Rp\s?600\.000")),
    ("1.800.000", re.compile(r"1\.800\.000")),
    ("1 kredit per 1.000 trade", re.compile(r"\b1\s+(kredit|credits?)\s+per\s+1[.,]000\s+trade", re.I)),
    ("EOD 1 kredit", re.compile(r"\bEOD\b[^\n\d]{0,40}(?<![\d.,])1\s*(kredit|credits?|クレジット|크레딧|點|点)", re.I)),
]


def _doc_files() -> list[Path]:
    files = sorted(ROOT.glob("README*.md"))
    for d in ("docs", "examples", "spec"):
        if (ROOT / d).is_dir():
            files += sorted(p for p in (ROOT / d).rglob("*") if p.is_file())
    return files


def scan(text: str) -> list[str]:
    hits = []
    for i, line in enumerate(text.splitlines(), 1):
        for name, pat in STALE:
            m = pat.search(line)
            if m:
                hits.append(f"{i}: [{name}] {m.group(0)[:80]}")
    return hits


def test_no_stale_pricing_in_docs() -> None:
    bad = []
    for f in _doc_files():
        for h in scan(f.read_text(encoding="utf-8", errors="ignore")):
            bad.append(f"{f.relative_to(ROOT)}:{h}")
    assert not bad, "Tarif/paket lama ditemukan:\n" + "\n".join(bad)


def test_readmes_link_pricing() -> None:
    readmes = sorted(ROOT.glob("README*.md"))
    assert len(readmes) >= 6
    missing = [r.name for r in readmes if PRICING_URL not in r.read_text(encoding="utf-8")]
    assert not missing, f"README tanpa tautan {PRICING_URL}: {missing}"


@pytest.mark.parametrize(
    "text",
    [
        "Dev 25",
        "paket Pro",
        "Pro plan",
        "Rp180/kredit",
        "Rp600.000",
        "1.800.000",
        "respons 304 gratis",
        "304 responses are free",
        "304 tidak dipotong",
        "EOD 1 kredit",
        "1 kredit per 1.000 trade",
    ],
)
def test_detects_stale(text: str) -> None:
    assert scan(text)


@pytest.mark.parametrize(
    "text",
    [
        "Production Developer provider",
        "`/market/eod` 10 kredit per halaman",
        "0 untuk akun gratis dan error; 304 ditagih seperti respons penuh",
        "150.000 · Rp600.000",
        "Business 60.000 credits",
    ],
)
def test_allows_current(text: str) -> None:
    assert not scan(text)
