#!/usr/bin/env python3
"""주차별 '중대재해 알림 교육자료' PPTX를 사이트 데이터로 변환합니다.

사용법:
    python3 scripts/import_pptx.py <자료.pptx> [--id 2026-12-w1]

1) 파수(Fasoo) DRM 여부를 먼저 확인합니다. DRM이 걸린 파일은 열지 않고 중단합니다.
2) 슬라이드 텍스트와 포스터 이미지를 추출해 public/data/<id>.json, public/images/<id>/ 에 저장합니다.
3) public/data/weeks.json 목록에 해당 주차를 추가(또는 갱신)합니다.
"""
import argparse
import io
import json
import re
import sys
import zipfile
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

ROOT = Path(__file__).resolve().parent.parent
PUBLIC = ROOT / "public"


def check_drm(path: Path) -> None:
    """정상 OOXML(ZIP) 파일인지 확인. 아니면 DRM 의심으로 중단."""
    head = path.read_bytes()[:4096]
    if not head.startswith(b"PK\x03\x04"):
        sys.exit(f"[중단] {path.name}: 일반 PPTX(ZIP) 형식이 아닙니다. DRM(파수) 적용 파일로 보여 열지 않습니다. "
                 "DRM 해제 권한이 있는 담당자가 해제 후 다시 시도하세요.")
    lowered = head.lower()
    if any(k in lowered for k in (b"fasoo", b"drmone", b"fsdrm")):
        sys.exit(f"[중단] {path.name}: DRM 표식이 발견되어 열지 않습니다.")
    try:
        with zipfile.ZipFile(path) as z:
            if "ppt/presentation.xml" not in z.namelist():
                sys.exit(f"[중단] {path.name}: PPTX 구조가 아닙니다.")
    except zipfile.BadZipFile:
        sys.exit(f"[중단] {path.name}: 손상되었거나 DRM이 적용된 파일입니다.")


def iter_shapes(shapes):
    for s in shapes:
        if s.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from iter_shapes(s.shapes)
        else:
            yield s


def strip_num(line: str) -> str:
    return re.sub(r"^\s*\d+\.\s*", "", line).strip()


def after_colon(line: str) -> str:
    return line.split(":", 1)[1].strip() if ":" in line else strip_num(line)


def parse_case(lines: list[str]) -> dict:
    case = {"measures": [], "laws": []}
    section = None
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        m = re.match(r"^(\d+)\.\s*(.*)$", line)
        if m:
            n, body = int(m.group(1)), m.group(2)
            if n == 1:
                case["datetime"] = after_colon(body)
            elif n == 2:
                case["region"] = after_colon(body)
            elif n == 3:
                case["industry"] = after_colon(body)
            elif n == 4:
                case["summary"] = after_colon(body)
                section = "summary"
            elif n == 5:
                case["type"] = after_colon(body)
                section = None
            elif n == 6:
                section = "measures"
            elif n == 7:
                section = "laws"
                lm = re.search(r"\((.*)\)", body)
                case["lawSource"] = lm.group(1) if lm else body
            continue
        if section == "summary":
            case["summary"] += " " + line
        elif section == "measures":
            case["measures"].append(line.lstrip("-·• ").strip())
        elif section == "laws":
            if line.startswith("☞"):
                if not case["laws"]:
                    case["laws"].append({"article": "", "items": []})
                case["laws"][-1]["items"].append(line.lstrip("☞ ").strip())
            else:
                case["laws"].append({"article": line.lstrip("-·• ").strip(), "items": []})
    return case


def save_image(blob: bytes, dest: Path) -> None:
    im = Image.open(io.BytesIO(blob)).convert("RGB")
    if im.width > 1000:
        im = im.resize((1000, round(im.height * 1000 / im.width)), Image.LANCZOS)
    im.save(dest, "JPEG", quality=82, optimize=True, progressive=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pptx", type=Path)
    ap.add_argument("--id", help="주차 ID (예: 2026-12-w1). 생략 시 표지에서 추정")
    args = ap.parse_args()

    check_drm(args.pptx)
    prs = Presentation(str(args.pptx))
    slides = list(prs.slides)

    cover = [p.text.strip() for s in iter_shapes(slides[0].shapes) if s.has_text_frame
             for p in s.text_frame.paragraphs if p.text.strip()]
    cover_text = "\n".join(cover)
    week_m = re.search(r"(\d+)\s*월\s*(\d+)\s*주차", cover_text)
    date_m = re.search(r"(\d{4})\s*년\s*(\d+)\s*월\s*(\d+)\s*일", cover_text)
    year = int(date_m.group(1)) if date_m else None
    month, wk = (int(week_m.group(1)), int(week_m.group(2))) if week_m else (None, None)
    week_id = args.id or (f"{year}-{month:02d}-w{wk}" if year and month else None)
    if not week_id:
        sys.exit("주차를 표지에서 찾지 못했습니다. --id 2026-12-w1 형식으로 지정하세요.")
    org = next((l for l in cover if "파트" in l or "공장" in l), "")

    img_dir = PUBLIC / "images" / week_id
    img_dir.mkdir(parents=True, exist_ok=True)
    for old in img_dir.glob("*.jpg"):
        old.unlink()

    cases = []
    for idx, slide in enumerate(slides[1:], start=1):
        title, body_lines, poster = None, [], None
        for s in iter_shapes(slide.shapes):
            if s.shape_type == MSO_SHAPE_TYPE.PICTURE:
                w = s.width or 0
                # 배경(전면) 이미지가 아닌, 세로형 포스터를 선택
                if s.height and s.width and s.height > s.width:
                    if poster is None or w > poster.width:
                        poster = s
            if not s.has_text_frame:
                continue
            for p in s.text_frame.paragraphs:
                t = p.text.strip()
                if not t:
                    continue
                if "]" in t and t.startswith("[") and title is None:
                    title = t.split("]", 1)[1].strip()
                else:
                    body_lines.append(t)
        if not title:
            continue
        case = parse_case(body_lines)
        case["no"] = len(cases) + 1
        case["title"] = title
        if poster is not None:
            fn = f"case{case['no']:02d}.jpg"
            save_image(poster.image.blob, img_dir / fn)
            case["poster"] = f"images/{week_id}/{fn}"
        cases.append(case)

    data = {
        "id": week_id,
        "label": f"{year}년 {month}월 {wk}주차" if wk else week_id,
        "title": "공정회의 중대재해알림 발생 교육자료",
        "org": org,
        "published": f"{date_m.group(1)}-{int(date_m.group(2)):02d}-{int(date_m.group(3)):02d}" if date_m else "",
        "cases": cases,
    }
    (PUBLIC / "data" / f"{week_id}.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    idx_path = PUBLIC / "data" / "weeks.json"
    weeks = json.loads(idx_path.read_text(encoding="utf-8")) if idx_path.exists() else []
    weeks = [w for w in weeks if w["id"] != week_id]
    weeks.append({"id": week_id, "label": data["label"], "published": data["published"], "count": len(cases)})
    weeks.sort(key=lambda w: w["id"], reverse=True)
    idx_path.write_text(json.dumps(weeks, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"완료: {data['label']} / 사례 {len(cases)}건 → public/data/{week_id}.json")


if __name__ == "__main__":
    main()
