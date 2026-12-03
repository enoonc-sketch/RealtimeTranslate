"""SQLite Translation Memory (TM) with fuzzy matching and TMX 1.4b import/export.

Pure Python stdlib (sqlite3, difflib, xml.etree.ElementTree).
Designed for professional translators who reuse approved segments across
documents, projects, and CAT tools (Trados, MemoQ, OmegaT, Phrase).
"""
from __future__ import annotations

import difflib
import os
import re
import sqlite3
import threading
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

_WS_RE = re.compile(r"\s+")
XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"


@dataclass(frozen=True)
class TMMatch:
    source: str
    target: str
    sl: str
    tl: str
    score: float          # 0.0 ~ 1.0 (1.0 = exact match)
    domain: str
    engine: str
    uses: int
    updated_at: float


def _norm(text: str) -> str:
    return _WS_RE.sub(" ", (text or "").strip()).lower()


def _trigrams(s: str) -> set:
    if len(s) < 3:
        return {s} if s else set()
    return {s[i:i + 3] for i in range(len(s) - 2)}


class TranslationMemory:
    """Thread-safe SQLite Translation Memory store."""

    def __init__(self, db_path: str):
        self.db_path = db_path
        self._lock = threading.Lock()
        parent = os.path.dirname(os.path.abspath(db_path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    def _init_db(self) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS tm_units (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    src TEXT NOT NULL,
                    src_norm TEXT NOT NULL,
                    dst TEXT NOT NULL,
                    sl TEXT NOT NULL,
                    tl TEXT NOT NULL,
                    domain TEXT NOT NULL DEFAULT '',
                    engine TEXT NOT NULL DEFAULT '',
                    uses INTEGER NOT NULL DEFAULT 1,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL,
                    UNIQUE(src_norm, sl, tl, domain)
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_tm_lang ON tm_units(sl, tl, src_norm)"
            )

    def add(
        self,
        source: str,
        target: str,
        sl: str,
        tl: str,
        domain: str = "",
        engine: str = "",
    ) -> bool:
        """Insert or update a translation unit. Returns True if stored."""
        src = (source or "").strip()
        dst = (target or "").strip()
        if not src or not dst:
            return False
        now = time.time()
        sn = _norm(src)
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO tm_units (src, src_norm, dst, sl, tl, domain, engine, uses, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
                ON CONFLICT(src_norm, sl, tl, domain) DO UPDATE SET
                    src = excluded.src,
                    dst = excluded.dst,
                    engine = excluded.engine,
                    uses = tm_units.uses + 1,
                    updated_at = excluded.updated_at
                """,
                (src, sn, dst, sl or "auto", tl or "zh-CN", domain or "", engine or "", now, now),
            )
        return True

    def exact(self, source: str, sl: str, tl: str, domain: Optional[str] = None) -> Optional[TMMatch]:
        """Look up an exact (whitespace- and case-normalized) match."""
        sn = _norm(source)
        if not sn:
            return None
        with self._lock, self._connect() as conn:
            if domain is not None:
                row = conn.execute(
                    """
                    SELECT src, dst, sl, tl, domain, engine, uses, updated_at
                    FROM tm_units
                    WHERE src_norm = ? AND tl = ? AND (sl = ? OR ? = 'auto' OR sl = 'auto') AND domain = ?
                    ORDER BY uses DESC, updated_at DESC LIMIT 1
                    """,
                    (sn, tl, sl, sl, domain),
                ).fetchone()
            else:
                row = conn.execute(
                    """
                    SELECT src, dst, sl, tl, domain, engine, uses, updated_at
                    FROM tm_units
                    WHERE src_norm = ? AND tl = ? AND (sl = ? OR ? = 'auto' OR sl = 'auto')
                    ORDER BY uses DESC, updated_at DESC LIMIT 1
                    """,
                    (sn, tl, sl, sl),
                ).fetchone()
        if not row:
            return None
        return TMMatch(row[0], row[1], row[2], row[3], 1.0, row[4], row[5], row[6], row[7])

    def search(
        self,
        source: str,
        sl: str,
        tl: str,
        min_score: float = 0.75,
        limit: int = 5,
        domain: Optional[str] = None,
    ) -> List[TMMatch]:
        """Find exact and fuzzy TM matches sorted by descending similarity score."""
        sn = _norm(source)
        if not sn:
            return []
        min_score = max(0.0, min(1.0, float(min_score)))
        q_len = len(sn)
        q_tri = _trigrams(sn)

        with self._lock, self._connect() as conn:
            if domain is not None:
                rows = conn.execute(
                    """
                    SELECT src, src_norm, dst, sl, tl, domain, engine, uses, updated_at
                    FROM tm_units
                    WHERE tl = ? AND (sl = ? OR ? = 'auto' OR sl = 'auto') AND domain = ?
                    """,
                    (tl, sl, sl, domain),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT src, src_norm, dst, sl, tl, domain, engine, uses, updated_at
                    FROM tm_units
                    WHERE tl = ? AND (sl = ? OR ? = 'auto' OR sl = 'auto')
                    """,
                    (tl, sl, sl),
                ).fetchall()

        scored: List[TMMatch] = []
        for src, src_norm, dst, r_sl, r_tl, r_dom, r_eng, uses, upd in rows:
            if src_norm == sn:
                score = 1.0
            else:
                # Fast length-ratio upper bound before SequenceMatcher
                max_len = max(q_len, len(src_norm))
                min_len = min(q_len, len(src_norm))
                if max_len == 0 or (2.0 * min_len / (q_len + len(src_norm))) < min_score:
                    continue
                # Fast trigram overlap pre-filter for longer strings
                if q_len >= 8 and len(src_norm) >= 8:
                    cand_tri = _trigrams(src_norm)
                    overlap = len(q_tri & cand_tri) / max(1, min(len(q_tri), len(cand_tri)))
                    if overlap < max(0.2, min_score - 0.45):
                        continue
                score = difflib.SequenceMatcher(None, sn, src_norm).ratio()
            if score >= min_score:
                scored.append(TMMatch(src, dst, r_sl, r_tl, round(score, 4), r_dom, r_eng, uses, upd))

        scored.sort(key=lambda m: (-m.score, -m.uses, -m.updated_at))
        return scored[:max(1, int(limit))]

    def count(self) -> int:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) FROM tm_units").fetchone()
            return int(row[0]) if row else 0

    def all_units(self, limit: int = 50000) -> List[TMMatch]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                """
                SELECT src, dst, sl, tl, domain, engine, uses, updated_at
                FROM tm_units ORDER BY updated_at DESC LIMIT ?
                """,
                (int(limit),),
            ).fetchall()
        return [TMMatch(r[0], r[1], r[2], r[3], 1.0, r[4], r[5], r[6], r[7]) for r in rows]

    def export_tmx(self, path: str, sl: Optional[str] = None, tl: Optional[str] = None) -> int:
        """Export translation units to a standard TMX 1.4b UTF-8 XML file."""
        units = self.all_units()
        if sl:
            units = [u for u in units if u.sl == sl]
        if tl:
            units = [u for u in units if u.tl == tl]
        xml_text = dump_tmx_string(units)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(xml_text)
        return len(units)

    def import_tmx(self, path: str, domain: str = "") -> Tuple[int, int]:
        """Import translation units from a TMX 1.4b file. Returns ``(imported, skipped)``."""
        with open(path, "r", encoding="utf-8-sig") as f:
            xml_text = f.read()
        units, skipped = parse_tmx_string(xml_text)
        imported = 0
        for src, dst, u_sl, u_tl, u_dom in units:
            if self.add(src, dst, u_sl, u_tl, domain=domain or u_dom, engine="TMX"):
                imported += 1
            else:
                skipped += 1
        return imported, skipped


def dump_tmx_string(units: Sequence[TMMatch], srclang: str = "*all*") -> str:
    """Serialize TMMatch records into a valid TMX 1.4b XML string."""
    tmx = ET.Element("tmx", version="1.4")
    ET.SubElement(
        tmx,
        "header",
        {
            "creationtool": "RealtimeTranslate",
            "creationtoolversion": "3.0.0",
            "segtype": "sentence",
            "o-tmf": "RealtimeTranslate-TM",
            "adminlang": "en-US",
            "srclang": srclang,
            "datatype": "plaintext",
        },
    )
    body = ET.SubElement(tmx, "body")
    for u in units:
        tu = ET.SubElement(body, "tu")
        if u.domain:
            prop = ET.SubElement(tu, "prop", type="x-domain")
            prop.text = u.domain
        tuv_s = ET.SubElement(tu, "tuv", {XML_LANG: u.sl or "en"})
        ET.SubElement(tuv_s, "seg").text = u.source
        tuv_t = ET.SubElement(tu, "tuv", {XML_LANG: u.tl or "zh-CN"})
        ET.SubElement(tuv_t, "seg").text = u.target
    ET.indent(tmx, space="  ")
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(tmx, encoding="unicode") + "\n"


def parse_tmx_string(xml_text: str) -> Tuple[List[Tuple[str, str, str, str, str]], int]:
    """Parse a TMX 1.4b XML string. Returns ``([(src, dst, sl, tl, domain), ...], skipped)``."""
    root = ET.fromstring(xml_text)
    header = root.find("header")
    default_sl = (header.attrib.get("srclang") if header is not None else "") or ""
    body = root.find("body")
    if body is None:
        return [], 0

    out: List[Tuple[str, str, str, str, str]] = []
    skipped = 0
    for tu in body.findall("tu"):
        dom = ""
        for prop in tu.findall("prop"):
            if prop.attrib.get("type") in ("x-domain", "domain") and prop.text:
                dom = prop.text.strip()
                break
        tuvs = []
        for tuv in tu.findall("tuv"):
            lang = tuv.attrib.get(XML_LANG) or tuv.attrib.get("lang") or ""
            seg = tuv.find("seg")
            txt = "".join(seg.itertext()).strip() if seg is not None else ""
            if lang and txt:
                tuvs.append((lang, txt))
        if len(tuvs) < 2:
            skipped += 1
            continue
        # Pick source TUV matching srclang if specified, else first TUV
        src_idx = 0
        if default_sl and default_sl != "*all*":
            for i, (lg, _) in enumerate(tuvs):
                if lg.lower() == default_sl.lower():
                    src_idx = i
                    break
        sl, src = tuvs[src_idx]
        for j, (tl, dst) in enumerate(tuvs):
            if j == src_idx:
                continue
            out.append((src, dst, sl, tl, dom))
    return out, skipped
