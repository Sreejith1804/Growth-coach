import html
import json
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import httpx
from app.services import llm


@dataclass
class RawNewsEntry:
    title: str
    link: str
    raw_summary: str
    published_at: datetime | None
    source: str
    category: str


def _strip_html(raw: str) -> str:
    txt = re.sub(r"<[^>]+>", " ", html.unescape(raw or ""))
    return re.sub(r"\s+", " ", txt).strip()


def _parse_date(raw: str | None) -> datetime | None:
    if not raw:
        return None
    try:
        dt = parsedate_to_datetime(raw.strip())
        if dt.tzinfo:
            dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
        return dt
    except (ValueError, TypeError):
        try:
            dt = datetime.fromisoformat(raw.strip().replace("Z", "+00:00"))
            return dt.astimezone(timezone.utc).replace(tzinfo=None) if dt.tzinfo else dt
        except ValueError:
            return None


def parse_feed_xml(xml_text: str, source: str, category: str) -> list[RawNewsEntry]:
    root = ET.fromstring(xml_text)
    entries: list[RawNewsEntry] = []
    # RSS 2.0 <channel>/<item>
    for item in root.findall(".//item"):
        title = _strip_html(item.findtext("title") or "")
        link = (item.findtext("link") or "").strip()
        desc = _strip_html(item.findtext("description") or "")
        pub = _parse_date(item.findtext("pubDate"))
        if title and link:
            entries.append(RawNewsEntry(title, link, desc, pub, source, category))
    if entries:
        return entries
    # Atom <entry>
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    for entry in root.findall(".//atom:entry", ns) + root.findall(".//entry"):
        title = _strip_html(entry.findtext("atom:title", namespaces=ns) or entry.findtext("title") or "")
        link_el = entry.find("atom:link", ns) or entry.find("link")
        link = (link_el.attrib.get("href", "") if link_el is not None else "").strip()
        summary = _strip_html(
            entry.findtext("atom:summary", namespaces=ns)
            or entry.findtext("summary")
            or entry.findtext("atom:content", namespaces=ns)
            or ""
        )
        pub = _parse_date(entry.findtext("atom:updated", namespaces=ns) or entry.findtext("updated"))
        if title and link:
            entries.append(RawNewsEntry(title, link, summary, pub, source, category))
    return entries


class RSSFetcher:
    def fetch(self, url: str, source: str, category: str) -> list[RawNewsEntry]:
        r = httpx.get(url, timeout=15, follow_redirects=True)
        r.raise_for_status()
        return parse_feed_xml(r.text, source, category)


def get_fetcher() -> RSSFetcher:
    return RSSFetcher()


def _tokens(title: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", title.lower())
    stop = {"the", "a", "an", "in", "on", "of", "for", "to", "and", "with", "at", "by", "from", "is", "are"}
    return {w for w in words if w not in stop and len(w) > 1}


def deduplicate_entries(entries: list[RawNewsEntry]) -> list[RawNewsEntry]:
    """Merge duplicate stories across feeds by link or strong title overlap."""
    kept: list[RawNewsEntry] = []
    seen_links: set[str] = set()
    kept_tokens: list[set[str]] = []
    for e in entries:
        norm_link = e.link.split("?")[0].rstrip("/").lower()
        if norm_link in seen_links:
            continue
        toks = _tokens(e.title)
        is_dup = False
        for idx, existing in enumerate(kept_tokens):
            if not toks or not existing:
                continue
            overlap = len(toks & existing) / min(len(toks), len(existing))
            if overlap >= 0.6:
                # keep whichever has longer raw_summary
                if len(e.raw_summary) > len(kept[idx].raw_summary):
                    kept[idx] = e
                    kept_tokens[idx] = toks
                is_dup = True
                break
        if not is_dup:
            seen_links.add(norm_link)
            kept.append(e)
            kept_tokens.append(toks)
    return kept


def pick_top_items(entries: list[RawNewsEntry], limit: int = 5) -> list[RawNewsEntry]:
    india = [e for e in entries if e.category == "india"]
    world = [e for e in entries if e.category != "india"]
    picked: list[RawNewsEntry] = []
    picked.extend(india[:3])
    picked.extend(world[:2])
    if len(picked) < limit:
        used = {e.link for e in picked}
        for e in entries:
            if e.link not in used:
                picked.append(e)
                used.add(e.link)
                if len(picked) >= limit:
                    break
    return picked[:limit]


SYSTEM = """Summarise each news item in one plain sentence using ONLY the provided title and raw_summary.
Never add any fact, number, or claim that is not present in the provided text.
Return JSON only:
{"items": [{"index": 0, "summary": "..."}], "briefing_text": "Short spoken morning briefing covering these items."}"""


def summarize_entries(provider: llm.LLMProvider, items: list[RawNewsEntry]) -> tuple[list[str], str]:
    payload = [
        {"index": i, "category": e.category, "source": e.source, "title": e.title, "raw_summary": e.raw_summary}
        for i, e in enumerate(items)
    ]
    fallback_summaries = [
        (e.raw_summary.split(".")[0].strip() + ".") if e.raw_summary else e.title
        for e in items
    ]
    fallback_text = " ".join(f"{e.category.title()}: {s}" for e, s in zip(items, fallback_summaries))
    try:
        raw = provider.complete(SYSTEM, json.dumps(payload))
        match = re.search(r"\{.*\}", raw, re.S)
        data = json.loads(match.group() if match else raw)
        by_idx = {int(row["index"]): str(row["summary"]).strip() for row in data.get("items", [])}
        summaries = [by_idx.get(i) or fallback_summaries[i] for i in range(len(items))]
        text = str(data.get("briefing_text") or "").strip() or fallback_text
        return summaries, text
    except (llm.ProviderError, ValueError, KeyError, TypeError):
        return fallback_summaries, fallback_text
