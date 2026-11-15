import sqlite3
import pandas as pd

DB_PATH = "data/trendscope.db"
TABLE = None
COL_DATE = "pub_date"

conn = sqlite3.connect(DB_PATH)
tables = pd.read_sql("SELECT name FROM sqlite_master WHERE type='table'", conn)
print("테이블 목록")
print(tables)

if TABLE is None:
    TABLE = tables["name"].iloc[0]

df = pd.read_sql(f"SELECT * FROM {TABLE}", conn)
print("\n테이블:", TABLE)
print("크기:", df.shape)
print("컬럼:", df.columns.tolist())
print()
df.info()
print()
print(df.head())

if COL_DATE in df.columns:
    d = pd.to_datetime(df[COL_DATE], errors="coerce")
    if getattr(d.dt, "tz", None) is not None:
        d = d.dt.tz_convert("Asia/Seoul").dt.tz_localize(None)
    df["date"] = d
    df["day"] = df["date"].dt.date
    print("\n날짜 변환 실패:", df["date"].isna().sum())
    print("기간:", df["date"].min(), "~", df["date"].max())
else:
    print(f"\n'{COL_DATE}' 컬럼이 없습니다. 위 컬럼 목록을 보고 COL_DATE를 수정하세요.")

print("\n결측치")
print(df.isna().sum())

conn.close()