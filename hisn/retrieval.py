"""Runbook search over hisn/data/runbooks: offline BM25 with light stemming."""
from __future__ import annotations

import math
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path

RUNBOOK_DIR = Path(__file__).parent / "data" / "runbooks"

_TOKEN = re.compile(r"[a-z0-9]+")
_K1, _B = 1.5, 0.75
_TITLE_BOOST = 3  # the title is repeated this many times in the indexed text

# Query-side expansion: common analyst wording -> words the runbooks actually use.
_SYNONYMS = {
    "locked": "lockout", "lock": "lockout", "locking": "lockout",
    "exfil": "exfiltration", "exfiltrate": "exfiltration", "leak": "exfiltration",
    "ransom": "ransomware", "encrypt": "ransomware", "encrypted": "ransomware",
    "av": "antivirus", "virus": "malware", "trojan": "malware", "yara": "malware",
    "sqli": "sql", "xss": "web", "waf": "web", "http": "web",
    "nmap": "scan", "portscan": "port scan", "scanning": "scan",
    "privesc": "privilege escalation", "sudoers": "sudo", "setuid": "privilege",
    "ps": "powershell", "base64": "powershell encoded", "syscheck": "integrity",
    "fim": "integrity", "ssh": "ssh", "bruteforce": "brute force",
    "password": "login", "logon": "login",
}


def _stem(tok: str) -> str:
    for suffix in ("ing", "ed", "es", "s"):
        if tok.endswith(suffix) and len(tok) - len(suffix) >= 3:
            return tok[: -len(suffix)]
    return tok


def _tokens(text: str) -> list[str]:
    return [_stem(t) for t in _TOKEN.findall(text.lower())]


def _query_tokens(text: str) -> list[str]:
    out: list[str] = []
    for raw in _TOKEN.findall(text.lower()):
        out.append(_stem(raw))
        extra = _SYNONYMS.get(raw)
        if extra:
            out.extend(_stem(t) for t in extra.split())
    return out


def _parse(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    meta: dict[str, str] = {}
    body = text
    if text.startswith("---"):
        _, front, body = text.split("---", 2)
        for line in front.strip().splitlines():
            key, _, value = line.partition(":")
            meta[key.strip()] = value.strip()
    lines = [ln for ln in body.strip().splitlines() if not ln.startswith("#")]
    body_text = " ".join(ln.strip() for ln in lines if ln.strip())
    rid = meta.get("id", path.stem)
    title = meta.get("title", rid)
    return {"id": rid, "title": title, "body": body_text}


@lru_cache(maxsize=1)
def _index() -> dict:
    docs = [_parse(p) for p in sorted(RUNBOOK_DIR.glob("RB-*.md"))]
    tfs, lengths = [], []
    for d in docs:
        toks = _tokens(d["title"]) * _TITLE_BOOST + _tokens(d["body"])
        tfs.append(Counter(toks))
        lengths.append(len(toks))
    df: Counter = Counter()
    for tf in tfs:
        df.update(tf.keys())
    n = len(docs)
    idf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}
    return {"docs": docs, "tfs": tfs, "lengths": lengths,
            "avgdl": (sum(lengths) / n) if n else 0.0, "idf": idf}


def _snippet(body: str, limit: int = 200) -> str:
    return body if len(body) <= limit else body[:limit].rsplit(" ", 1)[0] + "…"


def search_runbooks(query: str, k: int = 3) -> list[dict]:
    """Search Hisn's SOC runbooks by keyword.

    Returns up to `k` results (clamped to 1-10), each `{"id", "title", "snippet", "score"}`,
    best first, ties broken by runbook ID ascending. A blank query returns `[]`.
    """
    if not isinstance(query, str) or not query.strip():
        return []
    k = max(1, min(10, int(k)))
    ix = _index()
    q = Counter(_query_tokens(query))
    scored = []
    for d, tf, dl in zip(ix["docs"], ix["tfs"], ix["lengths"]):
        score = 0.0
        for term, qcount in q.items():
            f = tf.get(term, 0)
            if not f:
                continue
            denom = f + _K1 * (1 - _B + _B * dl / ix["avgdl"])
            score += ix["idf"][term] * f * (_K1 + 1) / denom * (1 + 0.25 * (qcount - 1))
        scored.append((round(score, 6), d))
    scored.sort(key=lambda s: (-s[0], s[1]["id"]))
    return [{"id": d["id"], "title": d["title"], "snippet": _snippet(d["body"]), "score": s}
            for s, d in scored[:k]]