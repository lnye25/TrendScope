import html
import os
import re
from email.utils import parsedate_to_datetime

import requests
from dotenv import load_dotenv

load_dotenv()

API_URL = "https://naverapihub.apigw.ntruss.com/search/v1/news"


def _clean(text):
    text = re.sub(r"<[^>]+>", "", text or "")
    return html.unescape(text).strip()


def fetch_news(keyword, total=100, sort="date"):
    headers = {
        "X-NCP-APIGW-API-KEY-ID": os.getenv("NAVER_CLIENT_ID", "").strip(),
        "X-NCP-APIGW-API-KEY": os.getenv("NAVER_CLIENT_SECRET", "").strip(),
    }
    items = []
    start = 1
    while len(items) < total and start <= 1000:
        display = min(100, total - len(items))
        resp = requests.get(
            API_URL,
            headers=headers,
            params={"query": keyword, "display": display, "start": start, "sort": sort},
            timeout=10,
        )
        resp.raise_for_status()
        batch = resp.json().get("items", [])
        if not batch:
            break
        for it in batch:
            try:
                pub = parsedate_to_datetime(it["pubDate"]).isoformat()
            except Exception:
                pub = None
            items.append(
                {
                    "title": _clean(it.get("title")),
                    "description": _clean(it.get("description")),
                    "url": it.get("originallink") or it.get("link"),
                    "naver_link": it.get("link"),
                    "pub_date": pub,
                }
            )
        start += display
    return items


def _bigrams(text):
    text = re.sub(r"[^0-9a-zA-Z가-힣]", "", text.lower())
    return {text[i : i + 2] for i in range(len(text) - 1)}


def _jaccard(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def dedup(items, threshold=0.6):
    kept, seen_urls, kept_grams = [], set(), []
    for it in items:
        if it["url"] in seen_urls:
            continue
        grams = _bigrams(it["title"])
        if any(_jaccard(grams, g) >= threshold for g in kept_grams):
            continue
        seen_urls.add(it["url"])
        kept.append(it)
        kept_grams.append(grams)
    return kept