import sys
import time
from pathlib import Path

import db
from collector import dedup, fetch_news

KEYWORD_FILE = Path(__file__).parent / "keywords.txt"
TOTAL = 100
THRESHOLD = 0.6


def load_keywords():
    lines = KEYWORD_FILE.read_text(encoding="utf-8-sig").splitlines()
    return [ln.strip() for ln in lines if ln.strip() and not ln.strip().startswith("#")]


def main():
    db.init_db()
    keywords = load_keywords()
    if not keywords:
        print("keywords.txt에 수집할 키워드가 없습니다.")
        sys.exit(1)

    failed = []
    for kw in keywords:
        try:
            raw = fetch_news(kw, total=TOTAL)
            unique = dedup(raw, threshold=THRESHOLD)
            saved = db.save_news(kw, unique)
            db.record_collection(kw)
            print(f"[OK] {kw}: 수집 {len(raw)}건 → 중복 제거 {len(unique)}건 → 신규 {saved}건")
        except Exception as e:
            failed.append(kw)
            print(f"[FAIL] {kw}: {e}")
        time.sleep(0.5)

    if failed:
        print(f"실패한 키워드: {', '.join(failed)}")
        sys.exit(1)


if __name__ == "__main__":
    main()
