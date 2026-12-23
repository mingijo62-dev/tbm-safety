#!/usr/bin/env python3
"""안전보건공단 산업안전포털 '중대재해 사이렌' 게시판에서 새 '중대재해 발생 알림' 포스터를 받아옵니다.

사용법:
    python3 scripts/fetch_kosha.py [--week 2026-12-w2] [--date 2026-12-09]

- scripts/kosha_state.json 의 lastNo(마지막으로 반영한 게시물 번호)보다 새 게시물만 받습니다.
- '중대재해 발생 알림' 게시물만 대상입니다. ('~경보' 등 일반 예방자료는 제외)
- 결과: inbox/<주차ID>/kosha-<번호>.jpg 와 inbox/<주차ID>/manifest.json
- 새 게시물이 없으면 종료 코드 3으로 끝납니다.
"""
import argparse
import base64
import datetime as dt
import io
import json
import re
import sys
import urllib.request
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "scripts" / "kosha_state.json"
API = "https://portal.kosha.or.kr/api/portal24/bizC/p/CSADV50000/selectImprtnDsstrSirnList"
BOARD = "https://portal.kosha.or.kr/archive/imprtnDsstrAlrame/CSADV50000/CSADV50000M01"
KST = dt.timezone(dt.timedelta(hours=9))


def week_id_for(d: dt.date) -> tuple[str, str]:
    n = (d.day - 1) // 7 + 1
    return f"{d.year}-{d.month:02d}-w{n}", f"{d.year}년 {d.month}월 {n}주차"


def fetch_page(page: int, rows: int = 30) -> list[dict]:
    body = json.dumps({"crtrDate": "", "pstSeCd": "", "tpbizCd": "", "typeCd": "", "sggCd": "",
                       "ocrnDate": "", "page": page, "resultPageTotalCnt": 0, "rowsPerPage": rows}).encode()
    req = urllib.request.Request(API, data=body, method="POST", headers={
        "Content-Type": "application/json", "Referer": BOARD, "User-Agent": "Mozilla/5.0 (TBM-site updater)"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.load(r)
    if data.get("result") != "success":
        raise RuntimeError(f"API 오류: {data.get('message')}")
    return data["payload"]["imprtnDsstrSirnList"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--week", help="주차 ID (기본: 실행일 기준)")
    ap.add_argument("--date", help="기준일 YYYY-MM-DD (기본: 오늘, 한국시간)")
    ap.add_argument("--max-pages", type=int, default=5)
    ap.add_argument("--overwrite", action="store_true", help="이미 있는 주차 ID 사용 허용")
    ap.add_argument("--from-no", type=int, help="과거분 보충용: 이 번호부터 (상태 파일 무시)")
    ap.add_argument("--to-no", type=int, help="과거분 보충용: 이 번호까지")
    args = ap.parse_args()

    today = dt.date.fromisoformat(args.date) if args.date else dt.datetime.now(KST).date()
    week_id, label = week_id_for(today)
    if args.week:
        week_id = args.week
        m = re.match(r"(\d{4})-(\d{2})-w(\d)", week_id)
        label = f"{m.group(1)}년 {int(m.group(2))}월 {m.group(3)}주차" if m else week_id

    state = json.loads(STATE.read_text(encoding="utf-8"))
    last_no = int(state["lastNo"])
    upper = None
    if args.from_no:
        last_no, upper = args.from_no - 1, args.to_no
        args.max_pages = max(args.max_pages, 10)

    new = []
    for page in range(1, args.max_pages + 1):
        rows = fetch_page(page)
        if not rows:
            break
        for x in rows:
            if x["imprtnDsstrSirnNo"] > last_no and (upper is None or x["imprtnDsstrSirnNo"] <= upper):
                new.append(x)
        if min(x["imprtnDsstrSirnNo"] for x in rows) <= last_no:
            break

    posts = [x for x in new if "중대재해 발생 알림" in x["imprtnDsstrSirnNm"] and x.get("imgSrc")]
    skipped = [x["imprtnDsstrSirnNm"] for x in new if x not in posts]

    def sort_key(x):
        m = re.match(r"\((\d{6})\).*?\((\d+)\)", x["imprtnDsstrSirnNm"])
        return (m.group(1), int(m.group(2))) if m else ("999999", x["imprtnDsstrSirnNo"])
    posts.sort(key=sort_key)

    if not posts:
        print(f"새 '중대재해 발생 알림' 게시물이 없습니다. (마지막 반영 번호 {last_no}, 제외 {skipped})")
        sys.exit(3)

    if (ROOT / "public" / "data" / f"{week_id}.json").exists() and not args.overwrite:
        print(f"[중단] {label}({week_id})는 이미 사이트에 있습니다. 수요일이 아닌 날 실행했다면 "
              f"--week 로 새 주차 ID를 지정하세요. (기존 주차를 바꾸려면 --overwrite)")
        sys.exit(4)

    out = ROOT / "inbox" / week_id
    out.mkdir(parents=True, exist_ok=True)
    manifest = []
    for x in posts:
        no = x["imprtnDsstrSirnNo"]
        raw = base64.b64decode(x["imgSrc"].split(",", 1)[1])
        im = Image.open(io.BytesIO(raw)).convert("RGB")
        fn = f"kosha-{no}.jpg"
        im.save(out / fn, "JPEG", quality=85, optimize=True, progressive=True)
        manifest.append({"kosha_no": no, "post_title": x["imprtnDsstrSirnNm"], "registered": x["frstRegDt"],
                         "poster_file": fn, "size": list(im.size)})

    (out / "manifest.json").write_text(json.dumps({
        "week_id": week_id, "label": label, "published": today.isoformat(),
        "max_no": max(x["imprtnDsstrSirnNo"] for x in posts), "skipped": skipped, "posters": manifest,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{label}: 포스터 {len(manifest)}건 → inbox/{week_id}/ (제외 {len(skipped)}건: {skipped})")


if __name__ == "__main__":
    main()
