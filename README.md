# TBM 중대재해 사례 교육 사이트

주차별 「공정회의 중대재해알림 발생 교육자료」(PPTX)를 웹으로 옮겨, 각 현업이 TBM(작업 전 안전점검회의) 시간에 바로 쓸 수 있게 한 정적 사이트입니다.

## 기능
- 주차 선택, 재해 유형별 필터, 사례 카드 목록
- 사례 상세: 포스터 확대, 일시·지역·업태·재해형태, 재발방지대책, **장항공장 적용 설명**, 관련 법령
- **TBM 발표 모드**: 전체화면, 큰 글씨, ←/→ 키·스와이프로 넘김, 사례마다 「[장항공장 적용 설명]」 슬라이드, 마무리(핵심 메시지 모음) + 구호
- 카드의 `TBM` 체크로 오늘 다룰 사례만 골라 발표 (브라우저별 저장)
- 인쇄(선택된 사례만)

## 매주 자동 업데이트 (수요일)
안전보건공단 산업안전포털 「중대재해 사이렌」 게시판의 새 '중대재해 발생 알림' 포스터를 매주 수요일 자동으로 받아,
Claude가 포스터를 읽고 사이트 양식으로 작성해 배포합니다. 절차: [WEEKLY_UPDATE.md](WEEKLY_UPDATE.md)
- `scripts/fetch_kosha.py` — 새 포스터 받기 (`scripts/kosha_state.json` 의 마지막 반영 번호 이후)
- `scripts/build_week.py` — 작성된 사례 검증 후 사이트 데이터 등록
- `scripts/laws_library.json` — 검토된 관련 법령 조문 요약
- `scripts/plant_profile.json` — 「장항공장 적용 설명」 작성용 공장 설비·장소·작업 목록 (실제 명칭으로 수정 가능)

## PPT로 직접 추가하기
1. 새 주차 PPTX를 준비합니다. **파수 DRM이 걸린 파일은 사용할 수 없습니다** (스크립트가 자동으로 확인하고 중단합니다).
2. 변환:
   ```bash
   pip install python-pptx pillow
   python3 scripts/import_pptx.py "중대재해알림_12월2주차.pptx"
   ```
   표지의 `(12월 2주차)`, `2026년 12월 10일`에서 주차 ID(`2026-12-w2`)를 자동으로 만듭니다. 필요 시 `--id 2026-12-w2`로 지정.
3. 배포:
   ```bash
   npx vercel deploy --prod
   ```
   (GitHub 저장소와 연결해 두면 push만으로 자동 배포됩니다.)

PPTX 양식(슬라이드 1 표지, 이후 슬라이드마다 `[중대재해 발생 알림 교육자료] 제목` + 포스터 + `1. 일시 ~ 7. 관련 법령`)이 유지되어야 자동 변환됩니다.

## 구조
```
public/
  index.html, app.js, style.css
  data/weeks.json          # 주차 목록 (최신순)
  data/<주차ID>.json       # 주차별 사례 데이터
  images/<주차ID>/caseNN.jpg
scripts/import_pptx.py     # PPTX → 데이터 변환
```
