import sqlite3

from db import DB_PATH

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()

total = cur.execute("SELECT COUNT(*) FROM articles").fetchone()[0]
print("전체 기사 수:", total)

print("키워드별 기사 수:")
for keyword, count in cur.execute(
    "SELECT keyword, COUNT(*) FROM articles GROUP BY keyword ORDER BY COUNT(*) DESC"
):
    print(f"  {keyword}: {count}건")

dup = cur.execute(
    "SELECT COUNT(*) FROM (SELECT url FROM articles GROUP BY url HAVING COUNT(*) > 1)"
).fetchone()[0]
print("중복 URL 수:", dup)

row = cur.execute("SELECT MIN(pub_date), MAX(pub_date) FROM articles").fetchone()
print("발행일 범위:", row[0], "~", row[1])

conn.close()
