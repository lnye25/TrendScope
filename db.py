import html
import re
import sqlite3
from datetime import datetime
from email.utils import parsedate_to_datetime
from pathlib import Path

import pandas as pd

DB_PATH = str(Path(__file__).parent / "data" / "trendscope.db")

TAG_RE = re.compile(r"<[^>]+>")
SPACE_RE = re.compile(r"\s+")


def clean_text(text):
    if not isinstance(text, str):
        return ""
    text = html.unescape(text)
    text = TAG_RE.sub("", text)
    text = SPACE_RE.sub(" ", text)
    return text.strip()


def parse_date(value):
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        return parsedate_to_datetime(value).strftime("%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError):
        pass
    try:
        return pd.to_datetime(value).strftime("%Y-%m-%d %H:%M:%S")
    except (ValueError, TypeError):
        return None


def preprocess(df, keyword):
    df = df.copy()
    df["title"] = df["title"].apply(clean_text)
    df["description"] = df["description"].apply(clean_text)
    df["pub_date"] = df["pubDate"].apply(parse_date)
    df["url"] = df["originallink"].where(
        df["originallink"].fillna("").str.strip() != "", df["link"]
    )
    df["url"] = df["url"].fillna("").str.strip()
    df["keyword"] = keyword
    df["collected_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    df = df[(df["title"] != "") & (df["url"] != "") & df["pub_date"].notna()]
    df = df.drop_duplicates(subset="url", keep="first")
    return df[["keyword", "title", "description", "url", "pub_date", "collected_at"]]


def get_conn():
    return sqlite3.connect(DB_PATH)


def init_db():
    Path(DB_PATH).parent.mkdir(exist_ok=True)
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS articles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                keyword TEXT NOT NULL,
                title TEXT NOT NULL,
                description TEXT,
                url TEXT NOT NULL,
                pub_date TEXT NOT NULL,
                collected_at TEXT NOT NULL,
                UNIQUE(keyword, url)
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_keyword ON articles(keyword)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_pub_date ON articles(pub_date)")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS collections (
                keyword TEXT PRIMARY KEY,
                last_collected TEXT NOT NULL
            )
            """
        )


def save_articles(df):
    if df.empty:
        return 0
    with get_conn() as conn:
        before = conn.total_changes
        conn.executemany(
            """
            INSERT OR IGNORE INTO articles
            (keyword, title, description, url, pub_date, collected_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            df.itertuples(index=False, name=None),
        )
        return conn.total_changes - before


def get_articles(keyword=None, start=None, end=None, limit=100):
    query = "SELECT * FROM articles WHERE 1=1"
    params = []
    if keyword:
        query += " AND keyword = ?"
        params.append(keyword)
    if start:
        query += " AND pub_date >= ?"
        params.append(start)
    if end:
        query += " AND pub_date <= ?"
        params.append(end + " 23:59:59" if len(end) == 10 else end)
    query += " ORDER BY pub_date DESC LIMIT ?"
    params.append(limit)
    with get_conn() as conn:
        return pd.read_sql_query(query, conn, params=params)


def migrate_csv(csv_path):
    raw = pd.read_csv(csv_path)
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    df = pd.DataFrame(
        {
            "keyword": raw["keyword"].fillna("").astype(str).str.strip(),
            "title": raw["title"].apply(clean_text),
            "description": raw["description"].apply(clean_text),
            "url": raw["url"].fillna("").astype(str).str.strip(),
            "pub_date": raw["pub_date"].apply(parse_date),
            "collected_at": raw["collected_at"].fillna(now).astype(str),
        }
    )
    df = df[
        (df["keyword"] != "")
        & (df["title"] != "")
        & (df["url"] != "")
        & df["pub_date"].notna()
    ]
    df = df.drop_duplicates(subset="url", keep="first")
    return save_articles(df)


def _to_date(value):
    if isinstance(value, str):
        return parse_date(value)
    if hasattr(value, "strftime") and not pd.isna(value):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    return None


def _pick(item, *names):
    for name in names:
        value = item.get(name)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def save_news(keyword, items):
    if isinstance(items, pd.DataFrame):
        items = items.to_dict("records")
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    rows = []
    for item in items:
        title = clean_text(_pick(item, "title"))
        url = _pick(item, "url", "originallink", "link")
        pub_date = _to_date(item.get("pub_date", item.get("pubDate")))
        if not title or not url or not pub_date:
            continue
        description = clean_text(_pick(item, "description"))
        rows.append((keyword, title, description, url, pub_date, now))
    if not rows:
        return 0
    with get_conn() as conn:
        before = conn.total_changes
        conn.executemany(
            """
            INSERT OR IGNORE INTO articles
            (keyword, title, description, url, pub_date, collected_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            rows,
        )
        return conn.total_changes - before


def load_news(keyword, limit=200):
    with get_conn() as conn:
        conn.row_factory = sqlite3.Row
        cur = conn.execute(
            """
            SELECT title, description, url, pub_date
            FROM articles
            WHERE keyword = ?
            ORDER BY pub_date DESC
            LIMIT ?
            """,
            (keyword, limit),
        )
        rows = [dict(r) for r in cur.fetchall()]
    for r in rows:
        r["pub_date"] = r["pub_date"].replace(" ", "T") + "+09:00"
    return rows


def last_collected(keyword):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT last_collected FROM collections WHERE keyword = ?",
            (keyword,),
        ).fetchone()
    if not row:
        return None
    return datetime.strptime(row[0], "%Y-%m-%d %H:%M:%S")


def record_collection(keyword):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO collections (keyword, last_collected)
            VALUES (?, ?)
            ON CONFLICT(keyword) DO UPDATE SET last_collected = excluded.last_collected
            """,
            (keyword, now),
        )


def list_keywords(limit=10):
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT keyword, COUNT(*)
            FROM articles
            GROUP BY keyword
            ORDER BY MAX(collected_at) DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [(k, n) for k, n in rows]


if __name__ == "__main__":
    init_db()
    print("DB 초기화 완료")