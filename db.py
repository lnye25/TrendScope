import os
from datetime import datetime
from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).parent / "data"
NEWS_PATH = DATA_DIR / "news.csv"
LOG_PATH = DATA_DIR / "collect_log.csv"

NEWS_COLUMNS = [
    "keyword",
    "title",
    "description",
    "url",
    "naver_link",
    "pub_date",
    "collected_at",
]
LOG_COLUMNS = ["keyword", "collected_at"]
TIME_FORMAT = "%Y-%m-%d %H:%M:%S"


def _now():
    return datetime.now().strftime(TIME_FORMAT)


def _read(path, columns):
    if not path.exists():
        return pd.DataFrame(columns=columns)
    return pd.read_csv(path, encoding="utf-8-sig", dtype=str, keep_default_na=False)


def _write(df, path):
    tmp = path.with_suffix(".tmp")
    df.to_csv(tmp, index=False, encoding="utf-8-sig")
    os.replace(tmp, path)


def init_db():
    DATA_DIR.mkdir(exist_ok=True)
    for path, columns in ((NEWS_PATH, NEWS_COLUMNS), (LOG_PATH, LOG_COLUMNS)):
        if not path.exists():
            _write(pd.DataFrame(columns=columns), path)


def save_news(keyword, items):
    df = _read(NEWS_PATH, NEWS_COLUMNS)
    existing = set(df.loc[df["keyword"] == keyword, "url"])
    now = _now()
    new_rows = []
    for it in items:
        if it["url"] in existing:
            continue
        existing.add(it["url"])
        new_rows.append(
            {
                "keyword": keyword,
                "title": it["title"],
                "description": it["description"] or "",
                "url": it["url"],
                "naver_link": it["naver_link"] or "",
                "pub_date": it["pub_date"] or "",
                "collected_at": now,
            }
        )
    if new_rows:
        df = pd.concat([df, pd.DataFrame(new_rows, columns=NEWS_COLUMNS)], ignore_index=True)
        _write(df, NEWS_PATH)
    return len(new_rows)


def record_collection(keyword):
    df = _read(LOG_PATH, LOG_COLUMNS)
    row = pd.DataFrame([{"keyword": keyword, "collected_at": _now()}], columns=LOG_COLUMNS)
    _write(pd.concat([df, row], ignore_index=True), LOG_PATH)


def last_collected(keyword):
    df = _read(LOG_PATH, LOG_COLUMNS)
    times = df.loc[df["keyword"] == keyword, "collected_at"]
    if times.empty:
        return None
    return datetime.strptime(times.max(), TIME_FORMAT)


def load_news(keyword, limit=100):
    df = _read(NEWS_PATH, NEWS_COLUMNS)
    df = df[df["keyword"] == keyword].copy()
    if df.empty:
        return []
    df["_sort"] = pd.to_datetime(df["pub_date"], errors="coerce", utc=True)
    df = df.sort_values("_sort", ascending=False, na_position="last").head(limit)
    cols = ["title", "description", "url", "pub_date", "collected_at"]
    return df[cols].to_dict("records")


def list_keywords():
    df = _read(NEWS_PATH, NEWS_COLUMNS)
    if df.empty:
        return []
    df = df.reset_index()
    grouped = df.groupby("keyword").agg(n=("url", "count"), last=("index", "max"))
    grouped = grouped.sort_values("last", ascending=False)
    return [(k, int(r["n"])) for k, r in grouped.iterrows()]