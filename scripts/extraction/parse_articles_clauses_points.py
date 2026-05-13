from pathlib import Path
import re
import json


INPUT_PATH = Path("data/processed/blhs_full_text.txt")
OUTPUT_DIR = Path("data/processed/detail")

ARTICLES_PATH = OUTPUT_DIR / "law_articles.jsonl"
CLAUSES_PATH = OUTPUT_DIR / "law_clauses.jsonl"
POINTS_PATH = OUTPUT_DIR / "law_points.jsonl"


ARTICLE_RE = re.compile(r"^Điều\s+(\d+)\.\s*(.+)?$", re.IGNORECASE)
CLAUSE_RE = re.compile(r"^(\d+)\.\s+(.+)", re.IGNORECASE)
POINT_RE = re.compile(r"^([a-zđ])\)\s+(.+)", re.IGNORECASE)

CHAPTER_RE = re.compile(r"^Chương\s+([IVXLCDM]+)\.?\s*(.*)$", re.IGNORECASE)
SECTION_RE = re.compile(r"^Mục\s+(\d+)\.?\s*(.*)$", re.IGNORECASE)
SUBSECTION_RE = re.compile(r"^Tiểu mục\s+(\d+)\.?\s*(.*)$", re.IGNORECASE)


def normalize_line(line: str) -> str:
    line = line.replace("\xa0", " ")
    line = re.sub(r"\s+", " ", line)
    return line.strip()


def make_id(*parts) -> str:
    return "_".join(str(part).upper() for part in parts if part is not None)


def write_jsonl(path: Path, records: list[dict]):
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", encoding="utf-8") as f:
        for record in records:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")


def append_text(record: dict | None, text: str):
    if record is None:
        return

    if not record.get("text"):
        record["text"] = text
    else:
        record["text"] += "\n" + text


def parse_blhs_text():
    if not INPUT_PATH.exists():
        raise FileNotFoundError(f"Không tìm thấy file input: {INPUT_PATH}")

    raw_text = INPUT_PATH.read_text(encoding="utf-8", errors="ignore")

    lines = [
        normalize_line(line)
        for line in raw_text.splitlines()
        if normalize_line(line)
    ]

    articles = []
    clauses = []
    points = []

    current_chapter = None
    current_section = None
    current_subsection = None

    current_article = None
    current_clause = None
    current_point = None

    for line in lines:
        # =========================
        # CHƯƠNG
        # =========================
        chapter_match = CHAPTER_RE.match(line)
        if chapter_match:
            current_chapter = {
                "chapter_no": chapter_match.group(1).upper(),
                "chapter_title": chapter_match.group(2).strip() or None,
                "raw_text": line,
            }

            current_section = None
            current_subsection = None
            current_article = None
            current_clause = None
            current_point = None
            continue

        # Trường hợp file text có dạng:
        # Chương I
        # NHỮNG QUY ĐỊNH CHUNG
        if current_chapter and not current_chapter.get("chapter_title"):
            if not (
                ARTICLE_RE.match(line)
                or SECTION_RE.match(line)
                or SUBSECTION_RE.match(line)
                or CLAUSE_RE.match(line)
                or POINT_RE.match(line)
            ):
                current_chapter["chapter_title"] = line
                continue

        # =========================
        # MỤC
        # =========================
        section_match = SECTION_RE.match(line)
        if section_match:
            current_section = {
                "section_no": section_match.group(1),
                "section_title": section_match.group(2).strip() or None,
                "raw_text": line,
            }

            current_subsection = None
            current_article = None
            current_clause = None
            current_point = None
            continue

        # Trường hợp:
        # Mục 1
        # TÊN MỤC
        if current_section and not current_section.get("section_title"):
            if not (
                ARTICLE_RE.match(line)
                or SUBSECTION_RE.match(line)
                or CLAUSE_RE.match(line)
                or POINT_RE.match(line)
            ):
                current_section["section_title"] = line
                continue

        # =========================
        # TIỂU MỤC
        # =========================
        subsection_match = SUBSECTION_RE.match(line)
        if subsection_match:
            current_subsection = {
                "subsection_no": subsection_match.group(1),
                "subsection_title": subsection_match.group(2).strip() or None,
                "raw_text": line,
            }

            current_article = None
            current_clause = None
            current_point = None
            continue

        # Trường hợp:
        # Tiểu mục 1
        # TÊN TIỂU MỤC
        if current_subsection and not current_subsection.get("subsection_title"):
            if not (
                ARTICLE_RE.match(line)
                or CLAUSE_RE.match(line)
                or POINT_RE.match(line)
            ):
                current_subsection["subsection_title"] = line
                continue

        # =========================
        # ĐIỀU
        # =========================
        article_match = ARTICLE_RE.match(line)
        if article_match:
            article_no = article_match.group(1)
            title = (article_match.group(2) or "").strip()

            article_id = make_id("BLHS", "DIEU", article_no)

            current_article = {
                "article_id": article_id,
                "article_no": article_no,
                "title": title,
                "full_title": f"Điều {article_no}. {title}".strip(),
                "chapter_no": current_chapter["chapter_no"] if current_chapter else None,
                "chapter_title": current_chapter["chapter_title"] if current_chapter else None,
                "section_no": current_section["section_no"] if current_section else None,
                "section_title": current_section["section_title"] if current_section else None,
                "subsection_no": current_subsection["subsection_no"] if current_subsection else None,
                "subsection_title": current_subsection["subsection_title"] if current_subsection else None,
                "text": "",
                "citation_label": f"Điều {article_no} Bộ luật Hình sự 2015",
            }

            articles.append(current_article)

            current_clause = None
            current_point = None
            continue

        # =========================
        # KHOẢN
        # =========================
        clause_match = CLAUSE_RE.match(line)
        if clause_match and current_article:
            clause_no = clause_match.group(1)
            clause_text = line

            clause_id = make_id(
                "BLHS",
                "DIEU",
                current_article["article_no"],
                "KHOAN",
                clause_no,
            )

            current_clause = {
                "clause_id": clause_id,
                "article_id": current_article["article_id"],
                "article_no": current_article["article_no"],
                "clause_no": clause_no,
                "chapter_no": current_article["chapter_no"],
                "chapter_title": current_article["chapter_title"],
                "section_no": current_article["section_no"],
                "section_title": current_article["section_title"],
                "subsection_no": current_article["subsection_no"],
                "subsection_title": current_article["subsection_title"],
                "text": clause_text,
                "citation_label": (
                    f"Khoản {clause_no} Điều {current_article['article_no']} "
                    f"Bộ luật Hình sự 2015"
                ),
            }

            clauses.append(current_clause)
            append_text(current_article, clause_text)

            current_point = None
            continue

        # =========================
        # ĐIỂM
        # =========================
        point_match = POINT_RE.match(line)
        if point_match and current_article:
            point_no = point_match.group(1).lower()
            point_text = line

            # Nếu có điểm nhưng chưa có khoản hiện tại,
            # tạo khoản UNKNOWN để không mất dữ liệu.
            if current_clause is None:
                unknown_clause_id = make_id(
                    "BLHS",
                    "DIEU",
                    current_article["article_no"],
                    "KHOAN",
                    "UNKNOWN",
                )

                current_clause = {
                    "clause_id": unknown_clause_id,
                    "article_id": current_article["article_id"],
                    "article_no": current_article["article_no"],
                    "clause_no": "UNKNOWN",
                    "chapter_no": current_article["chapter_no"],
                    "chapter_title": current_article["chapter_title"],
                    "section_no": current_article["section_no"],
                    "section_title": current_article["section_title"],
                    "subsection_no": current_article["subsection_no"],
                    "subsection_title": current_article["subsection_title"],
                    "text": "",
                    "citation_label": (
                        f"Điều {current_article['article_no']} "
                        f"Bộ luật Hình sự 2015"
                    ),
                }

                clauses.append(current_clause)

            point_id = make_id(
                "BLHS",
                "DIEU",
                current_article["article_no"],
                "KHOAN",
                current_clause["clause_no"],
                "DIEM",
                point_no,
            )

            current_point = {
                "point_id": point_id,
                "article_id": current_article["article_id"],
                "clause_id": current_clause["clause_id"],
                "article_no": current_article["article_no"],
                "clause_no": current_clause["clause_no"],
                "point_no": point_no,
                "chapter_no": current_article["chapter_no"],
                "chapter_title": current_article["chapter_title"],
                "section_no": current_article["section_no"],
                "section_title": current_article["section_title"],
                "subsection_no": current_article["subsection_no"],
                "subsection_title": current_article["subsection_title"],
                "text": point_text,
                "citation_label": (
                    f"Điểm {point_no} khoản {current_clause['clause_no']} "
                    f"Điều {current_article['article_no']} Bộ luật Hình sự 2015"
                ),
            }

            points.append(current_point)

            append_text(current_clause, point_text)
            append_text(current_article, point_text)
            continue

        # =========================
        # DÒNG NỘI DUNG TIẾP THEO
        # =========================
        if current_point is not None:
            append_text(current_point, line)
            append_text(current_clause, line)
            append_text(current_article, line)

        elif current_clause is not None:
            append_text(current_clause, line)
            append_text(current_article, line)

        elif current_article is not None:
            append_text(current_article, line)

    write_jsonl(ARTICLES_PATH, articles)
    write_jsonl(CLAUSES_PATH, clauses)
    write_jsonl(POINTS_PATH, points)

    print("Parse done.")
    print(f"Input   : {INPUT_PATH}")
    print(f"Articles: {len(articles)} -> {ARTICLES_PATH}")
    print(f"Clauses : {len(clauses)} -> {CLAUSES_PATH}")
    print(f"Points  : {len(points)} -> {POINTS_PATH}")

    print("\nSample article:")
    if articles:
        print(json.dumps(articles[0], ensure_ascii=False, indent=2))

    print("\nSample clause:")
    if clauses:
        print(json.dumps(clauses[0], ensure_ascii=False, indent=2))

    print("\nSample point:")
    if points:
        print(json.dumps(points[0], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    parse_blhs_text()