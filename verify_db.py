import sqlite3

from db import DB_PATH, get_articles

conn = sqlite3.connect(DB_PATH)


def count(sql):
    return conn.execute(sql).fetchone()[0]


print("HTML 태그 남은 제목:", count("SELECT COUNT(*) FROM articles WHERE title LIKE '%<%>%'"))
print(
    "HTML 엔티티 남은 제목:",
    count("SELECT COUNT(*) FROM articles WHERE title LIKE '%&quot;%' OR title LIKE '%&amp;%'"),
)
print(
    "빈 제목/URL/날짜:",
    count("SELECT COUNT(*) FROM articles WHERE title='' OR url='' OR pub_date=''"),
)
print(
    "날짜 형식 이상:",
    count(
        "SELECT COUNT(*) FROM articles WHERE pub_date NOT GLOB "
        "'[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9] [0-9][0-9]:[0-9][0-9]:[0-9][0-9]'"
    ),
)
conn.close()

df = get_articles(keyword="AI", start="2026-11-11", end="2026-11-12", limit=5)
print(df[["keyword", "title", "pub_date"]])
