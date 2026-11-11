from datetime import datetime, timedelta

import pandas as pd
import streamlit as st

import db
from collector import dedup, fetch_news

CACHE_MINUTES = 60

db.init_db()

st.set_page_config(page_title="뉴스 트렌드", layout="wide")
st.title("AI 뉴스 트렌드 분석")

if "keyword" not in st.session_state:
    st.session_state.keyword = ""
if "force_refresh" not in st.session_state:
    st.session_state.force_refresh = False


def set_keyword(k):
    st.session_state.keyword = k


def request_refresh():
    st.session_state.force_refresh = True


with st.sidebar:
    st.header("설정")
    total = st.slider("수집할 기사 수", 50, 100, 100, step=10)
    threshold = st.slider("중복 판정 유사도", 0.3, 0.9, 0.6, step=0.05)

with st.form("search"):
    query = st.text_input("키워드", placeholder="관심 있는 키워드를 입력하세요")
    submitted = st.form_submit_button("검색", type="primary")

if submitted and query.strip():
    st.session_state.keyword = query.strip()

keyword = st.session_state.keyword


def is_stale(kw):
    last = db.last_collected(kw)
    return last is None or datetime.now() - last > timedelta(minutes=CACHE_MINUTES)


if keyword:
    force = st.session_state.force_refresh
    st.session_state.force_refresh = False
    if force or is_stale(keyword):
        try:
            with st.spinner(f"'{keyword}' 뉴스를 가져오는 중..."):
                raw = fetch_news(keyword, total=total)
                unique = dedup(raw, threshold=threshold)
                saved = db.save_news(keyword, unique)
                db.record_collection(keyword)
            st.success(
                f"수집 {len(raw)}건 → 중복 제거 후 {len(unique)}건 → 새로 저장 {saved}건"
            )
        except Exception as e:
            st.error(f"수집 중 오류가 발생했습니다: {e}")

    rows = db.load_news(keyword, limit=200)
    head, refresh = st.columns([6, 1])
    head.subheader(f"'{keyword}' 최신 뉴스")
    refresh.button("새로고침", on_click=request_refresh)
    if not rows:
        st.warning(f"'{keyword}'에 대한 뉴스가 없습니다.")
    else:
        last = db.last_collected(keyword)
        st.caption(
            f"저장된 기사 {len(rows)}건"
            + (f" · 마지막 수집 {last:%Y-%m-%d %H:%M}" if last else "")
        )
        df = pd.DataFrame(rows)
        df["pub_date"] = pd.to_datetime(df["pub_date"], errors="coerce", utc=True)
        st.dataframe(
            df[["pub_date", "title", "description", "url"]],
            column_config={
                "pub_date": "발행시간",
                "title": "제목",
                "description": "요약",
                "url": st.column_config.LinkColumn("링크"),
            },
            hide_index=True,
        )
else:
    st.info("키워드를 입력하고 검색해 보세요.")

recent = db.list_keywords()
if recent:
    with st.sidebar:
        st.header("최근 검색")
        for k, n in recent[:10]:
            st.button(f"{k} ({n}건)", key=f"recent_{k}", on_click=set_keyword, args=(k,))