#!/usr/bin/env python3
"""Agrégateur de veille d'actualités IA, Bourse & ETF, Finance & Macro (FR & EN).

Récupère des flux RSS officiels gratuits, nettoie et dédoublonne les articles,
affine leur catégorie par mots-clés sans API d'IA, puis écrit `data.json`.
"""

from __future__ import annotations

import calendar
from collections import Counter
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import html
import json
from pathlib import Path
import re
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from bs4 import BeautifulSoup
import feedparser
import requests

CATEGORIES = ("IA", "Bourse & ETF", "Finance & Macro")
MAX_ARTICLES = 100
MAX_PER_FEED = 18
TIMEOUT_SECONDS = 10
SUMMARY_MAX_LEN = 220
OUTPUT_PATH = Path(__file__).resolve().parent / "data.json"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
    "Accept-Language": "fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7",
}

FEEDS: list[dict[str, Any]] = [
    # --- FR / IA ---
    {
        "source": "ActuIA",
        "url": "https://www.actuia.com/feed/",
        "lang": "FR",
        "default_category": "IA",
        "generalist": False,
    },
    {
        "source": "Numerama Tech",
        "url": "https://www.numerama.com/tech/feed/",
        "lang": "FR",
        "default_category": "IA",
        "generalist": True,
    },
    # --- FR / Bourse & ETF ---
    {
        "source": "Investing.com FR",
        "url": "https://fr.investing.com/rss/news_25.rss",
        "lang": "FR",
        "default_category": "Bourse & ETF",
        "generalist": False,
    },
    {
        "source": "La Tribune Bourse",
        "url": "https://www.latribune.fr/rss/rubriques/bourse.html",
        "lang": "FR",
        "default_category": "Bourse & ETF",
        "generalist": True,
    },
    # --- FR / Finance & Macro ---
    {
        "source": "Le Figaro Économie",
        "url": "https://www.lefigaro.fr/rss/figaro_economie.xml",
        "lang": "FR",
        "default_category": "Finance & Macro",
        "generalist": True,
    },
    {
        "source": "Le Monde Économie",
        "url": "https://www.lemonde.fr/economie/rss_full.xml",
        "lang": "FR",
        "default_category": "Finance & Macro",
        "generalist": True,
    },
    # --- EN / IA ---
    {
        "source": "TechCrunch AI",
        "url": "https://techcrunch.com/category/artificial-intelligence/feed/",
        "lang": "EN",
        "default_category": "IA",
        "generalist": False,
    },
    {
        "source": "The Verge AI",
        "url": "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml",
        "lang": "EN",
        "default_category": "IA",
        "generalist": False,
    },
    # --- EN / Bourse & ETF ---
    {
        "source": "CNBC Investing",
        "url": "https://www.cnbc.com/id/15839069/device/rss/rss.html",
        "lang": "EN",
        "default_category": "Bourse & ETF",
        "generalist": True,
    },
    {
        "source": "MarketWatch",
        "url": "https://feeds.content.dowjones.io/public/rss/mw_topstories",
        "lang": "EN",
        "default_category": "Bourse & ETF",
        "generalist": True,
    },
    # --- EN / Finance & Macro ---
    {
        "source": "CNBC Economy",
        "url": "https://www.cnbc.com/id/20910258/device/rss/rss.html",
        "lang": "EN",
        "default_category": "Finance & Macro",
        "generalist": True,
    },
    {
        "source": "BBC Business",
        "url": "https://feeds.bbci.co.uk/news/business/rss.xml",
        "lang": "EN",
        "default_category": "Finance & Macro",
        "generalist": True,
    },
]

CATEGORY_PATTERNS: dict[str, list[re.Pattern[str]]] = {
    "IA": [
        re.compile(p, re.IGNORECASE)
        for p in (
            r"intelligence artificielle",
            r"artificial intelligence",
            r"\bia\b",
            r"\bai\b",
            r"\bopenai\b",
            r"\bchatgpt\b",
            r"\bgpt-\d",
            r"\bclaude\b",
            r"\banthropic\b",
            r"\bgemini\b",
            r"\bdeepmind\b",
            r"\bmistral\b",
            r"\bllm\b",
            r"\bllms\b",
            r"machine learning",
            r"deep learning",
            r"\bnvidia\b",
            r"\bperplexity\b",
            r"\bcopilot\b",
            r"hugging face",
            r"\bsora\b",
            r"\bllama\b",
            r"modèle de langage",
            r"ia générative",
            r"generative ai",
            r"agent ia",
            r"ai agent",
            r"\bneural\b",
        )
    ],
    "Bourse & ETF": [
        re.compile(p, re.IGNORECASE)
        for p in (
            r"\betf\b",
            r"\betfs\b",
            r"s&p\s*500",
            r"cac\s*40",
            r"\bnasdaq\b",
            r"dow jones",
            r"msci world",
            r"\bstoxx\b",
            r"\bbourse\b",
            r"\bboursier\b",
            r"\bboursière\b",
            r"\bactions\b",
            r"wall street",
            r"stock market",
            r"\bstocks\b",
            r"\bequities\b",
            r"\bdividende\b",
            r"\bdividend\b",
            r"\bindice\b",
            r"\bindices\b",
            r"\bpea\b",
            r"\bcto\b",
            r"\bnyse\b",
            r"\beuronext\b",
            r"\bearnings\b",
            r"résultats trimestriels",
            r"\bvalorisation\b",
            r"\bcapitalisation\b",
            r"\bipo\b",
            r"introduction en bourse",
            r"rachat d'actions",
            r"\bbuyback\b",
            r"\brally\b",
            r"bull market",
            r"bear market",
            r"\btrackers\b",
            r"\bvanguard\b",
            r"\bblackrock\b",
            r"\bamundi\b",
            r"\bishares\b",
        )
    ],
    "Finance & Macro": [
        re.compile(p, re.IGNORECASE)
        for p in (
            r"\bfed\b",
            r"federal reserve",
            r"réserve fédérale",
            r"\bbce\b",
            r"\becb\b",
            r"banque centrale",
            r"central bank",
            r"\binflation\b",
            r"\bdéflation\b",
            r"\bdésinflation\b",
            r"taux d'intérêt",
            r"taux directeurs",
            r"interest rate",
            r"rate cut",
            r"rate hike",
            r"\bpib\b",
            r"\bgdp\b",
            r"\brécession\b",
            r"\brecession\b",
            r"croissance économique",
            r"dette publique",
            r"\bdéficit\b",
            r"\bobligations\b",
            r"\bbonds\b",
            r"\btreasury\b",
            r"\byield\b",
            r"\boat\b",
            r"\bmacro\b",
            r"\bchômage\b",
            r"\bunemployment\b",
            r"\bemploi\b",
            r"\bpayroll\b",
            r"\bcpi\b",
            r"\bpce\b",
            r"\btariffs\b",
            r"droits de douane",
            r"\bfmi\b",
            r"\bimf\b",
            r"banque mondiale",
            r"\bpétrole\b",
            r"\bopep\b",
            r"\bopec\b",
            r"\bor\b",
            r"\bforex\b",
            r"\bdollar\b",
            r"\beuro\b",
            r"\bcrédit\b",
            r"\bimmobilier\b",
            r"\bfiscalité\b",
            r"\bbudget\b",
            r"\bimpôt\b",
        )
    ],
}

TRACKING_PARAMS_PREFIXES = ("utm_",)
TRACKING_PARAMS_EXACT = {"fbclid", "gclid", "xtor", "ref", "mc_cid", "mc_eid"}


def clean_text(raw: str | None, max_len: int | None = None) -> str:
    """Supprime le HTML, décode les entités et tronque proprement si demandé."""
    if not raw:
        return ""
    text = BeautifulSoup(raw, "html.parser").get_text(separator=" ", strip=True)
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    if max_len is not None and len(text) > max_len:
        cut = text[: max_len - 1]
        if " " in cut:
            cut = cut.rsplit(" ", 1)[0]
        text = cut.rstrip(" ,;:-") + "…"
    return text


def normalize_url(url: str) -> str:
    """Normalise une URL pour le dédoublonnage (retire tracking, fragment, slash final)."""
    parsed = urlparse(url.strip())
    query_items = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=False)
        if not k.lower().startswith(TRACKING_PARAMS_PREFIXES)
        and k.lower() not in TRACKING_PARAMS_EXACT
    ]
    cleaned = parsed._replace(
        scheme=parsed.scheme.lower(),
        netloc=parsed.netloc.lower(),
        path=parsed.path.rstrip("/"),
        query=urlencode(query_items),
        fragment="",
    )
    return urlunparse(cleaned)


def normalize_title(title: str) -> str:
    """Normalise un titre pour détecter les doublons entre sources."""
    lowered = title.lower()
    lowered = re.sub(r"[^\w\s]", " ", lowered)
    return re.sub(r"\s+", " ", lowered).strip()


def parse_published(entry: Any, now_utc: datetime) -> str:
    """Convertit la date de publication d'une entrée RSS/Atom en ISO UTC (...Z)."""
    dt: datetime | None = None

    for key in ("published_parsed", "updated_parsed"):
        parsed_struct = entry.get(key)
        if parsed_struct:
            try:
                timestamp = calendar.timegm(parsed_struct)
                dt = datetime.fromtimestamp(timestamp, tz=timezone.utc)
                break
            except (TypeError, ValueError, OverflowError):
                continue

    if dt is None:
        for key in ("published", "updated"):
            raw_date = entry.get(key)
            if raw_date:
                try:
                    candidate = parsedate_to_datetime(raw_date)
                    if candidate.tzinfo is None:
                        candidate = candidate.replace(tzinfo=timezone.utc)
                    else:
                        candidate = candidate.astimezone(timezone.utc)
                    dt = candidate
                    break
                except (TypeError, ValueError):
                    continue

    if dt is None:
        dt = now_utc

    max_future = now_utc + timedelta(days=1)
    if dt > max_future:
        dt = now_utc

    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def classify_article(
    title: str, summary: str, default_category: str, generalist: bool
) -> str:
    """Assigne une catégorie par défaut ou affine par mots-clés pour les sources généralistes."""
    if not generalist:
        return default_category

    haystack = f"{title} {summary}"
    scores: dict[str, int] = {cat: 0 for cat in CATEGORIES}
    for category, patterns in CATEGORY_PATTERNS.items():
        for pattern in patterns:
            if pattern.search(haystack):
                scores[category] += 1

    best_score = max(scores.values())
    if best_score == 0:
        return default_category

    best_categories = [cat for cat, score in scores.items() if score == best_score]
    if default_category in best_categories:
        return default_category
    return best_categories[0]


def fetch_feed(feed: dict[str, Any], now_utc: datetime) -> list[dict[str, str]]:
    """Télécharge et parse un flux RSS/Atom avec timeout et gestion d'erreurs isolée."""
    source = feed["source"]
    url = feed["url"]
    lang = feed["lang"]
    default_category = feed["default_category"]
    generalist = feed["generalist"]

    try:
        response = requests.get(url, headers=HEADERS, timeout=TIMEOUT_SECONDS)
        response.raise_for_status()
        parsed = feedparser.parse(response.content)

        if parsed.bozo and not parsed.entries:
            print(f"[WARN] {source} ({lang}) : flux invalide ({parsed.bozo_exception})")
            return []

        articles: list[dict[str, str]] = []
        for entry in parsed.entries[:MAX_PER_FEED]:
            title = clean_text(entry.get("title"))
            link = (entry.get("link") or "").strip()
            if not title or not link or not link.startswith(("http://", "https://")):
                continue

            raw_summary = entry.get("summary") or entry.get("description") or ""
            if not raw_summary and entry.get("content"):
                raw_summary = entry["content"][0].get("value", "")
            summary = clean_text(raw_summary, max_len=SUMMARY_MAX_LEN)

            category = classify_article(title, summary, default_category, generalist)
            published_at = parse_published(entry, now_utc)

            articles.append(
                {
                    "title": title,
                    "link": link,
                    "summary": summary,
                    "source": source,
                    "category": category,
                    "lang": lang,
                    "published_at": published_at,
                }
            )

        if articles:
            print(f"[OK] {source} ({lang}) : {len(articles)} articles")
        else:
            print(f"[WARN] {source} ({lang}) : 0 article récupéré")
        return articles
    except Exception as exc:
        print(f"[ERROR] {source} ({lang}) : {exc}")
        return []


def deduplicate_and_sort(articles: list[dict[str, str]]) -> list[dict[str, str]]:
    """Trie du plus récent au plus ancien, dédoublonne par URL/titre et limite à 100."""
    sorted_articles = sorted(
        articles, key=lambda item: item["published_at"], reverse=True
    )

    seen_urls: set[str] = set()
    seen_titles: set[str] = set()
    unique: list[dict[str, str]] = []

    for article in sorted_articles:
        norm_url = normalize_url(article["link"])
        norm_title = normalize_title(article["title"])
        if norm_url in seen_urls or (norm_title and norm_title in seen_titles):
            continue
        seen_urls.add(norm_url)
        if norm_title:
            seen_titles.add(norm_title)
        unique.append(article)
        if len(unique) >= MAX_ARTICLES:
            break

    return unique


def main() -> None:
    now_utc = datetime.now(timezone.utc)
    collected: list[dict[str, str]] = []

    for feed in FEEDS:
        collected.extend(fetch_feed(feed, now_utc))

    articles = deduplicate_and_sort(collected)

    payload = {
        "last_updated": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "articles": articles,
    }

    OUTPUT_PATH.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    counts = Counter((item["category"], item["lang"]) for item in articles)
    print("\nRépartition finale :")
    for category in CATEGORIES:
        fr_count = counts[(category, "FR")]
        en_count = counts[(category, "EN")]
        print(f"  - {category}: FR={fr_count}, EN={en_count}")
    print(f"Total écrit dans {OUTPUT_PATH.name} : {len(articles)} articles")


if __name__ == "__main__":
    main()
