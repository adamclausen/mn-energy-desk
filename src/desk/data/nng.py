"""Northern Natural Gas (NNG) / FERC public notice & OFO Risk Brief checker."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from datetime import datetime, timezone

from desk.config import NNG_NOTICES_URL
from desk.http import fetch_text

CRITICAL_KEYWORDS = (
    "operational flow order",
    "critical notice",
    "curtailment order",
    "system overrun",
    "force majeure",
    "emergency notice",
    "active ofo",
)
AMBER_KEYWORDS = (
    "planned maintenance",
    "unplanned maintenance",
    "pipeline constraint",
    "capacity allocation",
    "system overrun limitation",
    "cold weather advisory",
    "high demand watch",
)


@dataclass(frozen=True)
class RiskBrief:
    status: str  # GREEN | AMBER | RED | UNKNOWN
    headline: str
    detail: str
    notices_found: list[str]
    source_url: str
    checked_at_utc: str
    feed_ok: bool

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def _strip_html_noise(raw_html: str) -> str:
    """Remove script/style/nav/footer blocks so boilerplate links do not trigger false alerts."""
    cleaned = re.sub(r"<(script|style|nav|footer|header)[^>]*>.*?</\1>", " ", raw_html, flags=re.IGNORECASE | re.DOTALL)
    cleaned = re.sub(r"<[^>]+>", " ", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def classify_notice_text(text: str) -> tuple[str, list[str]]:
    """Classify plain text from pipeline notice postings into GREEN/AMBER/RED."""
    lower = text.lower()
    hits_red = [kw for kw in CRITICAL_KEYWORDS if re.search(rf"\b{re.escape(kw)}\b", lower)]
    # Standalone 'ofo' only when not buried in generic words; match with word boundaries + alert context
    if not hits_red and re.search(r"\bofo\b", lower):
        if re.search(r"\b(active|effective|issued|alert|critical|mandatory|notice)\b", lower):
            hits_red.append("ofo")
    if hits_red:
        return "RED", hits_red
    hits_amber = [kw for kw in AMBER_KEYWORDS if re.search(rf"\b{re.escape(kw)}\b", lower)]
    if not hits_amber and re.search(r"\bmaintenance\b", lower):
        hits_amber.append("maintenance")
    if hits_amber:
        return "AMBER", hits_amber
    return "GREEN", []


def _fetch_nng_news_alerts() -> tuple[str, list[str], list[str]]:
    """Scan Google News RSS for recent NNG OFO / Force Majeure / curtailment headlines."""
    import xml.etree.ElementTree as ET

    rss_url = (
        "https://news.google.com/rss/search?"
        "q=%22Northern+Natural+Gas%22+(OFO+OR+%22Force+Majeure%22+OR+curtailment+OR+outage)+when%3A7d"
        "&hl=en-US&gl=US&ceid=US:en"
    )
    raw = fetch_text(rss_url, max_retries=1, timeout=15)
    root = ET.fromstring(raw)
    titles: list[str] = []
    for item in root.findall("./channel/item")[:6]:
        t = (item.findtext("title") or "").strip()
        if t:
            titles.append(t)
    if not titles:
        return "GREEN", [], []
    joined = " | ".join(titles)
    status, hits = classify_notice_text(joined)
    # Any Force Majeure / OFO headline is escalated at least to AMBER (with headlines shown)
    if status == "RED":
        return "AMBER", hits, titles[:3]
    return status, hits, titles[:3]


def fetch_nng_risk_brief(url: str = NNG_NOTICES_URL) -> RiskBrief:
    """Check NNG public postings + recent news headlines for OFO / Force Majeure alerts.

    Never fails the daily desk run if the upstream page blocks automated reads or times out.
    """
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    site_status, site_hits, feed_ok = "GREEN", [], False
    try:
        html = fetch_text(url, max_retries=2)
        stripped = _strip_html_noise(html)
        site_status, site_hits = classify_notice_text(stripped)
        feed_ok = True
    except Exception:  # noqa: BLE001
        pass

    news_status, news_hits, headlines = "GREEN", [], []
    try:
        news_status, news_hits, headlines = _fetch_nng_news_alerts()
        feed_ok = True
    except Exception:  # noqa: BLE001
        pass

    rank = {"GREEN": 0, "AMBER": 1, "RED": 2}
    final_status = site_status if rank.get(site_status, 0) >= rank.get(news_status, 0) else news_status
    combined_hits = list(dict.fromkeys(site_hits + news_hits))

    if not feed_ok:
        return RiskBrief(
            status="UNKNOWN",
            headline="NNG feed unreachable — check postings manually",
            detail="Fallback triggered. Trading signals remain unaffected.",
            notices_found=[],
            source_url=url,
            checked_at_utc=now,
            feed_ok=False,
        )
    if headlines and final_status in ("AMBER", "RED"):
        return RiskBrief(
            status=final_status,
            headline=f"NNG pipeline alert flagged ({len(headlines)} recent headline(s))",
            detail=headlines[0] + (" — monitor Twin Cities basis & OFOs." if len(headlines) == 1 else f" (+{len(headlines)-1} more) — monitor Twin Cities basis & OFOs."),
            notices_found=combined_hits[:6],
            source_url=url,
            checked_at_utc=now,
            feed_ok=True,
        )
    if final_status == "RED":
        return RiskBrief(
            status="RED",
            headline="Active pipeline alert keywords detected on NNG postings",
            detail=f"Matched terms: {', '.join(combined_hits[:5])}. Verify OFO/curtailment impact before executing.",
            notices_found=combined_hits[:6],
            source_url=url,
            checked_at_utc=now,
            feed_ok=True,
        )
    if final_status == "AMBER":
        return RiskBrief(
            status="AMBER",
            headline="Advisory / constraint keywords detected on NNG postings",
            detail=f"Matched terms: {', '.join(combined_hits[:5])}. Monitor basis spreads and imbalance rules.",
            notices_found=combined_hits[:6],
            source_url=url,
            checked_at_utc=now,
            feed_ok=True,
        )
    return RiskBrief(
        status="GREEN",
        headline="No critical OFO or curtailment flags detected",
        detail="Northern Natural Gas public notice & recent news scan returned normal operating conditions.",
        notices_found=[],
        source_url=url,
        checked_at_utc=now,
        feed_ok=True,
    )
