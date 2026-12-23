#!/usr/bin/env python3
"""inbox/<주차ID>/cases.json (포스터를 읽고 작성한 사례 데이터)을 검증해 사이트 데이터로 등록합니다.

사용법:
    python3 scripts/build_week.py inbox/2026-12-w2

cases.json 형식 (배열, 포스터 순서대로):
[
  {
    "poster_file": "kosha-960.jpg",
    "title": "○○ 현장 ○○ 떨어짐 사고",          # '~ 사고'로 끝나는 짧은 제목
    "datetime": "‘26년 12월 2일(수) 10:30분",
    "region": "경기도 화성",
    "industry": "건설업",                         # 건설업 / 제조업 / 기타업
    "summary": "...하다 ...하여 중대재해 발생",
    "type": "추락(떨어짐)",
    "measures": ["대책 1", "대책 2"],
    "laws": [{"article": "제42조(추락의 방지)", "items": ["...할 것"]}],
    "lawSource": "산업안전보건기준에 관한 규칙",
    "plant": {                                    # 장항공장 적용 설명 (WEEKLY_UPDATE.md 참고)
      "cause": ["원인 1", "원인 2"],
      "places": ["장항공장 유사 위험 장소·작업 1", "2"],
      "checks": ["현장 확인 사항 1", "2", "3"],
      "asks": ["~하세요 1", "~해 주세요 2"],
      "message": "한 문장 핵심 메시지",
      "source": "근거 문서 (예: 위험성평가 JSA / SPOOL ROLL 적재 작업방법)"
    }
  }
]
성공하면 public/data, public/images, weeks.json 을 갱신하고 scripts/kosha_state.json 의 lastNo 를 올립니다.
"""
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PUBLIC = ROOT / "public"
TYPES = ["추락(떨어짐)", "부딪힘(충돌)", "맞음(낙하)", "무너짐(붕괴)", "끼임(협착)", "깔림·뒤집힘", "감전",
         "화재", "폭발", "질식", "중독", "넘어짐(전도)", "절단·베임", "빠짐(익사)", "기타"]
REQUIRED = ["poster_file", "title", "datetime", "region", "industry", "summary", "type", "measures", "laws"]


def fail(msg):
    sys.exit(f"[검증 실패] {msg}")


PLANT_KEYS = ["cause", "places", "checks", "asks"]


def check_plant(i, p):
    if p is None:   # 장항공장 적용 설명은 AI Atlas 결과를 받은 뒤 채움 (없으면 'AI Atlas 확인 전' 표시)
        return
    for k in PLANT_KEYS:
        v = p.get(k)
        if not isinstance(v, list) or not v or not all(isinstance(x, str) and x.strip() for x in v):
            fail(f"사례 {i}: plant.{k} 는 비어 있지 않은 문자열 배열이어야 합니다.")
    if not isinstance(p.get("message"), str) or not p["message"].strip():
        fail(f"사례 {i}: plant.message(핵심 메시지)가 없습니다.")


def clean_plant(p):
    out = {k: [x.strip() for x in p[k]] for k in PLANT_KEYS}
    out["message"] = p["message"].strip()
    if isinstance(p.get("source"), str) and p["source"].strip():
        out["source"] = p["source"].strip()   # AI Atlas 등 근거 문서명
    if p.get("match") in ("상", "중", "하", "없음"):
        out["match"] = p["match"]               # 작업지도서 적합도
    if isinstance(p.get("reason"), str) and p["reason"].strip():
        out["reason"] = p["reason"].strip()
    return out


def main():
    if len([a for a in sys.argv if a != "--overwrite"]) != 2:
        fail("사용법: build_week.py inbox/<주차ID>")
    inbox = Path([a for a in sys.argv[1:] if a != "--overwrite"][0]).resolve()
    manifest = json.loads((inbox / "manifest.json").read_text(encoding="utf-8"))
    cases_in = json.loads((inbox / "cases.json").read_text(encoding="utf-8"))
    week_id = manifest["week_id"]
    if (PUBLIC / "data" / f"{week_id}.json").exists() and "--overwrite" not in sys.argv:
        fail(f"{week_id} 주차가 이미 사이트에 있습니다. 덮어쓰려면 --overwrite 를 붙이세요.")

    posters = {p["poster_file"] for p in manifest["posters"]}
    if not isinstance(cases_in, list) or not cases_in:
        fail("cases.json 은 비어 있지 않은 배열이어야 합니다.")
    used = set()
    for i, c in enumerate(cases_in, 1):
        for k in REQUIRED:
            if not c.get(k):
                fail(f"사례 {i}: '{k}' 값이 없습니다.")
        if c["poster_file"] not in posters:
            fail(f"사례 {i}: poster_file '{c['poster_file']}' 이 manifest 에 없습니다.")
        if c["poster_file"] in used:
            fail(f"사례 {i}: poster_file 중복")
        used.add(c["poster_file"])
        if c["type"] not in TYPES:
            fail(f"사례 {i}: type '{c['type']}' 은 허용 목록이 아닙니다: {TYPES}")
        if not re.search(r"\d+월\s*\d+일", c["datetime"]):
            fail(f"사례 {i}: datetime 형식 확인 필요 ('{c['datetime']}')")
        if not all(isinstance(m, str) and m for m in c["measures"]):
            fail(f"사례 {i}: measures 는 문자열 배열이어야 합니다.")
        for l in c["laws"]:
            if not l.get("article") or not l.get("items"):
                fail(f"사례 {i}: laws 항목에 article/items 가 필요합니다.")
        check_plant(i, c.get("plant"))
    missing = posters - used
    if missing:
        print(f"[주의] cases.json 에 없는 포스터: {sorted(missing)} (제외된 것으로 처리)")

    img_dir = PUBLIC / "images" / week_id
    if img_dir.exists():
        shutil.rmtree(img_dir)
    img_dir.mkdir(parents=True)
    cases = []
    for n, c in enumerate(cases_in, 1):
        fn = f"case{n:02d}.jpg"
        shutil.copyfile(inbox / c["poster_file"], img_dir / fn)
        cases.append({
            "no": n, "title": c["title"].strip(), "datetime": c["datetime"].strip(), "region": c["region"].strip(),
            "industry": c["industry"].strip(), "summary": c["summary"].strip(), "type": c["type"],
            "measures": [m.strip() for m in c["measures"]],
            "laws": [{"article": l["article"].strip(), "items": [x.strip() for x in l["items"]]} for l in c["laws"]],
            "lawSource": c.get("lawSource") or "산업안전보건기준에 관한 규칙",
            "poster": f"images/{week_id}/{fn}",
        })
        if c.get("plant"):
            cases[-1]["plant"] = clean_plant(c["plant"])

    data = {"id": week_id, "label": manifest["label"], "title": "공정회의 중대재해알림 발생 교육자료",
            "org": "장항공장 안전보건파트", "published": manifest["published"], "source": "안전보건공단 산업안전포털 중대재해 사이렌",
            "cases": cases}
    (PUBLIC / "data" / f"{week_id}.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    idx_path = PUBLIC / "data" / "weeks.json"
    weeks = [w for w in json.loads(idx_path.read_text(encoding="utf-8")) if w["id"] != week_id]
    weeks.append({"id": week_id, "label": data["label"], "published": data["published"], "count": len(cases)})
    weeks.sort(key=lambda w: w["id"], reverse=True)
    idx_path.write_text(json.dumps(weeks, ensure_ascii=False, indent=2), encoding="utf-8")

    state_path = ROOT / "scripts" / "kosha_state.json"
    state = json.loads(state_path.read_text(encoding="utf-8"))
    if int(manifest["max_no"]) > int(state["lastNo"]):
        state["lastNo"] = int(manifest["max_no"])
        state["lastWeek"] = week_id
    state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"완료: {data['label']} 사례 {len(cases)}건 등록 (lastNo={state['lastNo']})")


if __name__ == "__main__":
    main()
