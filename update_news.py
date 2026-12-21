#!/usr/bin/env python3
"""Agrégateur de veille V2 : articles (FR & EN, sans cookie-wall) + vidéos YouTube (FR).

Récupère des flux RSS officiels gratuits et les flux YouTube Atom officiels,
nettoie et dédoublonne les contenus, affine les catégories par mots-clés sans IA,
puis écrit `data.json`.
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
MAX_PER_FEED = 15
MAX_MEDIA = 75
MAX_PER_CHANNEL = 8
TIMEOUT_SECONDS = 12
SUMMARY_MAX_LEN = 420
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

# Sources d'articles propres, ouvertes et sans cookie-wall bloquant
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
        "source": "Korben",
        "url": "https://korben.info/feed",
        "lang": "FR",
        "default_category": "IA",
        "generalist": True,
    },
    {
        "source": "Siècle Digital",
        "url": "https://siecledigital.fr/feed/",
        "lang": "FR",
        "default_category": "IA",
        "generalist": True,
    },
    # --- FR / Bourse & ETF ---
    {
        "source": "Café de la Bourse",
        "url": "https://www.cafedelabourse.com/feed",
        "lang": "FR",
        "default_category": "Bourse & ETF",
        "generalist": False,
    },
    {
        "source": "Avenue des Investisseurs",
        "url": "https://avenuedesinvestisseurs.fr/feed/",
        "lang": "FR",
        "default_category": "Bourse & ETF",
        "generalist": True,
    },
    # --- FR / Finance & Macro ---
    {
        "source": "The Conversation Éco",
        "url": "https://theconversation.com/fr/economie/articles.atom",
        "lang": "FR",
        "default_category": "Finance & Macro",
        "generalist": True,
    },
    {
        "source": "FIPECO",
        "url": "https://www.fipeco.fr/rss.xml",
        "lang": "FR",
        "default_category": "Finance & Macro",
        "generalist": True,
    },
    # --- EN / IA ---
    {
        "source": "OpenAI News",
        "url": "https://openai.com/news/rss.xml",
        "lang": "EN",
        "default_category": "IA",
        "generalist": False,
    },
    {
        "source": "Google DeepMind",
        "url": "https://deepmind.google/blog/rss.xml",
        "lang": "EN",
        "default_category": "IA",
        "generalist": False,
    },
    # --- EN / Bourse & ETF ---
    {
        "source": "ETF Trends",
        "url": "https://www.etftrends.com/feed/",
        "lang": "EN",
        "default_category": "Bourse & ETF",
        "generalist": False,
    },
    {
        "source": "A Wealth of Common Sense",
        "url": "https://awealthofcommonsense.com/feed/",
        "lang": "EN",
        "default_category": "Bourse & ETF",
        "generalist": True,
    },
    # --- EN / Finance & Macro ---
    {
        "source": "BCE (ECB Press)",
        "url": "https://www.ecb.europa.eu/rss/press.html",
        "lang": "EN",
        "default_category": "Finance & Macro",
        "generalist": False,
    },
    {
        "source": "Federal Reserve",
        "url": "https://www.federalreserve.gov/feeds/press_all.xml",
        "lang": "EN",
        "default_category": "Finance & Macro",
        "generalist": False,
    },
]

# 15 chaînes YouTube francophones (flux RSS/Atom officiels vérifiés)
YOUTUBE_CHANNELS: list[dict[str, str]] = [
    # --- IA ---
    {
        "channel": "Defend Intelligence",
        "channel_id": "UCnEHCrot2HkySxMTmDPhZyg",
        "category": "IA",
    },
    {
        "channel": "Underscore_",
        "channel_id": "UCWedHS9qKebauVIK2J7383g",
        "category": "IA",
    },
    {
        "channel": "Ludovic Salenne",
        "channel_id": "UCnnYqSNKKygemgmxC9PyLTw",
        "category": "IA",
    },
    {
        "channel": "Shubham Sharma",
        "channel_id": "UCLKx4-_XO5sR0AO0j8ye7zQ",
        "category": "IA",
    },
    {
        "channel": "Benjamin Code",
        "channel_id": "UCLOAPb7ATQUs_nDs9ViLcMw",
        "category": "IA",
    },
    # --- Bourse & ETF ---
    {
        "channel": "Xavier Delmas",
        "channel_id": "UCpqxWAAu4VyZ7X3VwHbtZtQ",
        "category": "Bourse & ETF",
    },
    {
        "channel": "S'investir (Matthieu Louvet)",
        "channel_id": "UCjKvFMbYVKOnBDarCtXfEww",
        "category": "Bourse & ETF",
    },
    {
        "channel": "Finary",
        "channel_id": "UCRCCAnVyzDTcqNYh0pDcq7Q",
        "category": "Bourse & ETF",
    },
    {
        "channel": "Zonebourse",
        "channel_id": "UCttrZYux2uArhx0SJ79vSfg",
        "category": "Bourse & ETF",
    },
    {
        "channel": "Nicolas Chéron",
        "channel_id": "UCq0ziDwwrbypsReqS44bfJw",
        "category": "Bourse & ETF",
    },
    # --- Finance & Macro ---
    {
        "channel": "Heu?reka",
        "channel_id": "UC7sXGI8p8PvKosLWagkK9wQ",
        "category": "Finance & Macro",
    },
    {
        "channel": "Grand Angle",
        "channel_id": "UCWtD8JN9hkxL5TJL_ktaNZA",
        "category": "Finance & Macro",
    },
    {
        "channel": "Stupid Economics",
        "channel_id": "UCyJDHgrsUKuWLe05GvC2lng",
        "category": "Finance & Macro",
    },
    {
        "channel": "La Martingale",
        "channel_id": "UCb8KDnmjQ_qpeLtFVSpLP1g",
        "category": "Finance & Macro",
    },
    {
        "channel": "Marc Fiorentino (Meilleurtaux)",
        "channel_id": "UCt2GVK8Qy7UGTkgssSTWHcQ",
        "category": "Finance & Macro",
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
            r"assurance-vie",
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
    """Télécharge et parse un flux RSS/Atom d'articles avec timeout et try/except isolé."""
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


def fetch_youtube_channel(
    ch: dict[str, str], now_utc: datetime
) -> list[dict[str, str]]:
    """Télécharge et parse le flux RSS/Atom officiel d'une chaîne YouTube francophone."""
    channel = ch["channel"]
    channel_id = ch["channel_id"]
    category = ch["category"]
    url = f"https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}"

    try:
        response = requests.get(url, headers=HEADERS, timeout=TIMEOUT_SECONDS)
        response.raise_for_status()
        parsed = feedparser.parse(response.content)

        if parsed.bozo and not parsed.entries:
            print(f"[WARN] [YT] {channel} ({category}) : flux invalide ({parsed.bozo_exception})")
            return []

        videos: list[dict[str, str]] = []
        for entry in parsed.entries[:MAX_PER_CHANNEL]:
            title = clean_text(entry.get("title"))
            link = (entry.get("link") or "").strip()
            if not title or not link or not link.startswith(("http://", "https://")):
                continue

            video_id = (entry.get("yt_videoid") or "").strip()
            thumbnail = ""
            if video_id:
                thumbnail = f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"
            elif entry.get("media_thumbnail"):
                thumbnail = (entry["media_thumbnail"][0].get("url") or "").strip()

            published_at = parse_published(entry, now_utc)

            videos.append(
                {
                    "title": title,
                    "link": link,
                    "channel": channel,
                    "category": category,
                    "lang": "FR",
                    "published_at": published_at,
                    "thumbnail": thumbnail,
                }
            )

        if videos:
            print(f"[OK] [YT] {channel} ({category}) : {len(videos)} vidéos")
        else:
            print(f"[WARN] [YT] {channel} ({category}) : 0 vidéo récupérée")
        return videos
    except Exception as exc:
        print(f"[ERROR] [YT] {channel} ({category}) : {exc}")
        return []


def deduplicate_and_sort(
    items: list[dict[str, str]], max_items: int
) -> list[dict[str, str]]:
    """Trie du plus récent au plus ancien, dédoublonne par URL/titre et tronque."""
    sorted_items = sorted(items, key=lambda item: item["published_at"], reverse=True)

    seen_urls: set[str] = set()
    seen_titles: set[str] = set()
    unique: list[dict[str, str]] = []

    for item in sorted_items:
        norm_url = normalize_url(item["link"])
        norm_title = normalize_title(item["title"])
        if norm_url in seen_urls or (norm_title and norm_title in seen_titles):
            continue
        seen_urls.add(norm_url)
        if norm_title:
            seen_titles.add(norm_title)
        unique.append(item)
        if len(unique) >= max_items:
            break

    return unique


def main() -> None:
    now_utc = datetime.now(timezone.utc)

    print("=== Flux RSS Articles (FR & EN) ===")
    collected_articles: list[dict[str, str]] = []
    for feed in FEEDS:
        collected_articles.extend(fetch_feed(feed, now_utc))
    articles = deduplicate_and_sort(collected_articles, MAX_ARTICLES)

    print("\n=== Chaînes YouTube FR (Vidéos & Podcasts) ===")
    collected_media: list[dict[str, str]] = []
    for channel in YOUTUBE_CHANNELS:
        collected_media.extend(fetch_youtube_channel(channel, now_utc))
    media = deduplicate_and_sort(collected_media, MAX_MEDIA)

    payload = {
        "last_updated": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "articles": articles,
        "media": media,
    }

    OUTPUT_PATH.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    art_counts = Counter((item["category"], item["lang"]) for item in articles)
    media_counts = Counter(item["category"] for item in media)
    print("\nRépartition Articles :")
    for category in CATEGORIES:
        print(
            f"  - {category}: FR={art_counts[(category, 'FR')]}, EN={art_counts[(category, 'EN')]}"
        )
    print("Répartition Vidéos & Podcasts (FR) :")
    for category in CATEGORIES:
        print(f"  - {category}: FR={media_counts[category]}")
    print(
        f"Total écrit dans {OUTPUT_PATH.name} : {len(articles)} articles, {len(media)} vidéos"
    )


if __name__ == "__main__":
    main()
