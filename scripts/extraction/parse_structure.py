from pathlib import Path
import re
import json


INPUT_PATH = Path("data/processed/blhs_full_text.txt")
OUTPUT_DIR = Path("data/processed/structure")

PARTS_PATH = OUTPUT_DIR / "law_parts.jsonl"
CHAPTERS_PATH = OUTPUT_DIR / "law_chapters.jsonl"
SECTIONS_PATH = OUTPUT_DIR / "law_sections.jsonl"
SUBSECTIONS_PATH = OUTPUT_DIR / "law_subsections.jsonl"
STRUCTURE_PATH = OUTPUT_DIR / "law_high_level_structure.jsonl"


PART_RE = re.compile(r"^Phần\s+thứ\s+(.+)", re.IGNORECASE)
CHAPTER_RE = re.compile(r"^Chương\s+([IVXLCDM]+)\.?\s*(.*)$", re.IGNORECASE)
SECTION_RE = re.compile(r"^Mục\s+(\d+)\.?\s*(.*)$", re.IGNORECASE)
SUBSECTION_RE = re.compile(r"^Tiểu mục\s+(\d+)\.?\s*(.*)$", re.IGNORECASE)
ARTICLE_RE = re.compile(r"^Điều\s+(\d+)\.\s*(.*)$", re.IGNORECASE)


def normalize_line(line: str) -> str:
    line = line.replace("\xa0", " ")
    line = re.sub(r"\s+", " ", line)
    return line.strip()


def write_jsonl(path: Path, records: list[dict]):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for record in records:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")


def make_id(*parts) -> str:
    return "_".join(str(p).upper() for p in parts if p is not None)


def is_heading_title_candidate(line: str) -> bool:
    """
    Dòng có thể là tiêu đề của Chương/Mục/Tiểu mục nếu không phải mốc pháp lý khác.
    """
    return not (
        PART_RE.match(line)
        or CHAPTER_RE.match(line)
        or SECTION_RE.match(line)
        or SUBSECTION_RE.match(line)
        or ARTICLE_RE.match(line)
        or re.match(r"^\d+\.", line)
        or re.match(r"^[a-zđ]\)", line, re.IGNORECASE)
    )


def parse_high_level_structure():
    if not INPUT_PATH.exists():
        raise FileNotFoundError(f"Không tìm thấy file: {INPUT_PATH}")

    raw_text = INPUT_PATH.read_text(encoding="utf-8", errors="ignore")

    lines = [
        normalize_line(line)
        for line in raw_text.splitlines()
        if normalize_line(line)
    ]

    parts = []
    chapters = []
    sections = []
    subsections = []
    structure = []

    current_part = None
    current_chapter = None
    current_section = None
    current_subsection = None

    pending_heading = None

    for line in lines:
        # ======================
        # PHẦN
        # ======================
        part_match = PART_RE.match(line)
        if part_match:
            part_title = line
            part_id = make_id("BLHS", "PHAN", len(parts) + 1)

            current_part = {
                "part_id": part_id,
                "part_no": str(len(parts) + 1),
                "title": part_title,
                "raw_text": line,
            }

            parts.append(current_part)
            structure.append({
                "type": "part",
                "id": part_id,
                "title": part_title,
                "parent_id": None,
                "parent_type": None,
            })

            current_chapter = None
            current_section = None
            current_subsection = None
            pending_heading = None
            continue

        # ======================
        # CHƯƠNG
        # ======================
        chapter_match = CHAPTER_RE.match(line)
        if chapter_match:
            chapter_no = chapter_match.group(1).upper()
            chapter_title = chapter_match.group(2).strip() or None
            chapter_id = make_id("BLHS", "CHUONG", chapter_no)

            current_chapter = {
                "chapter_id": chapter_id,
                "chapter_no": chapter_no,
                "title": chapter_title,
                "parent_part_id": current_part["part_id"] if current_part else None,
                "parent_part_title": current_part["title"] if current_part else None,
                "raw_text": line,
            }

            chapters.append(current_chapter)
            structure.append({
                "type": "chapter",
                "id": chapter_id,
                "title": chapter_title,
                "parent_id": current_part["part_id"] if current_part else None,
                "parent_type": "part" if current_part else None,
            })

            current_section = None
            current_subsection = None

            pending_heading = {
                "level": "chapter",
                "record": current_chapter,
                "structure_record": structure[-1],
            } if chapter_title is None else None

            continue

        # Nếu dòng sau "Chương I" là title chương
        if pending_heading and pending_heading["level"] == "chapter":
            if is_heading_title_candidate(line):
                pending_heading["record"]["title"] = line
                pending_heading["structure_record"]["title"] = line
                pending_heading = None
                continue
            else:
                pending_heading = None

        # ======================
        # MỤC
        # ======================
        section_match = SECTION_RE.match(line)
        if section_match:
            section_no = section_match.group(1)
            section_title = section_match.group(2).strip() or None

            parent_prefix = current_chapter["chapter_no"] if current_chapter else "UNKNOWN"
            section_id = make_id("BLHS", "CHUONG", parent_prefix, "MUC", section_no)

            current_section = {
                "section_id": section_id,
                "section_no": section_no,
                "title": section_title,
                "parent_chapter_id": current_chapter["chapter_id"] if current_chapter else None,
                "parent_chapter_no": current_chapter["chapter_no"] if current_chapter else None,
                "parent_chapter_title": current_chapter["title"] if current_chapter else None,
                "parent_part_id": current_part["part_id"] if current_part else None,
                "parent_part_title": current_part["title"] if current_part else None,
                "raw_text": line,
            }

            sections.append(current_section)
            structure.append({
                "type": "section",
                "id": section_id,
                "title": section_title,
                "parent_id": current_chapter["chapter_id"] if current_chapter else None,
                "parent_type": "chapter" if current_chapter else None,
            })

            current_subsection = None

            pending_heading = {
                "level": "section",
                "record": current_section,
                "structure_record": structure[-1],
            } if section_title is None else None

            continue

        # Nếu dòng sau "Mục 1" là title mục
        if pending_heading and pending_heading["level"] == "section":
            if is_heading_title_candidate(line):
                pending_heading["record"]["title"] = line
                pending_heading["structure_record"]["title"] = line
                pending_heading = None
                continue
            else:
                pending_heading = None

        # ======================
        # TIỂU MỤC
        # ======================
        subsection_match = SUBSECTION_RE.match(line)
        if subsection_match:
            subsection_no = subsection_match.group(1)
            subsection_title = subsection_match.group(2).strip() or None

            chapter_prefix = current_chapter["chapter_no"] if current_chapter else "UNKNOWN"
            section_prefix = current_section["section_no"] if current_section else "UNKNOWN"

            subsection_id = make_id(
                "BLHS",
                "CHUONG",
                chapter_prefix,
                "MUC",
                section_prefix,
                "TIEUMUC",
                subsection_no,
            )

            current_subsection = {
                "subsection_id": subsection_id,
                "subsection_no": subsection_no,
                "title": subsection_title,
                "parent_section_id": current_section["section_id"] if current_section else None,
                "parent_section_no": current_section["section_no"] if current_section else None,
                "parent_section_title": current_section["title"] if current_section else None,
                "parent_chapter_id": current_chapter["chapter_id"] if current_chapter else None,
                "parent_chapter_no": current_chapter["chapter_no"] if current_chapter else None,
                "parent_chapter_title": current_chapter["title"] if current_chapter else None,
                "parent_part_id": current_part["part_id"] if current_part else None,
                "parent_part_title": current_part["title"] if current_part else None,
                "raw_text": line,
            }

            subsections.append(current_subsection)
            structure.append({
                "type": "subsection",
                "id": subsection_id,
                "title": subsection_title,
                "parent_id": current_section["section_id"] if current_section else None,
                "parent_type": "section" if current_section else None,
            })

            pending_heading = {
                "level": "subsection",
                "record": current_subsection,
                "structure_record": structure[-1],
            } if subsection_title is None else None

            continue

        # Nếu dòng sau "Tiểu mục 1" là title tiểu mục
        if pending_heading and pending_heading["level"] == "subsection":
            if is_heading_title_candidate(line):
                pending_heading["record"]["title"] = line
                pending_heading["structure_record"]["title"] = line
                pending_heading = None
                continue
            else:
                pending_heading = None

        # ======================
        # ĐIỀU
        # ======================
        article_match = ARTICLE_RE.match(line)
        if article_match:
            article_no = article_match.group(1)
            article_title = article_match.group(2).strip() or None
            article_id = make_id("BLHS", "DIEU", article_no)

            structure.append({
                "type": "article",
                "id": article_id,
                "article_no": article_no,
                "title": article_title,
                "parent_part_id": current_part["part_id"] if current_part else None,
                "parent_part_title": current_part["title"] if current_part else None,
                "parent_chapter_id": current_chapter["chapter_id"] if current_chapter else None,
                "parent_chapter_no": current_chapter["chapter_no"] if current_chapter else None,
                "parent_chapter_title": current_chapter["title"] if current_chapter else None,
                "parent_section_id": current_section["section_id"] if current_section else None,
                "parent_section_no": current_section["section_no"] if current_section else None,
                "parent_section_title": current_section["title"] if current_section else None,
                "parent_subsection_id": current_subsection["subsection_id"] if current_subsection else None,
                "parent_subsection_no": current_subsection["subsection_no"] if current_subsection else None,
                "parent_subsection_title": current_subsection["title"] if current_subsection else None,
                "citation_label": f"Điều {article_no} Bộ luật Hình sự 2015",
            })

            pending_heading = None
            continue

    write_jsonl(PARTS_PATH, parts)
    write_jsonl(CHAPTERS_PATH, chapters)
    write_jsonl(SECTIONS_PATH, sections)
    write_jsonl(SUBSECTIONS_PATH, subsections)
    write_jsonl(STRUCTURE_PATH, structure)

    print("Parse high-level structure done.")
    print(f"Parts      : {len(parts)} -> {PARTS_PATH}")
    print(f"Chapters   : {len(chapters)} -> {CHAPTERS_PATH}")
    print(f"Sections   : {len(sections)} -> {SECTIONS_PATH}")
    print(f"Subsections: {len(subsections)} -> {SUBSECTIONS_PATH}")
    print(f"Structure  : {len(structure)} -> {STRUCTURE_PATH}")

    if chapters:
        print("\nSample chapter:")
        print(json.dumps(chapters[0], ensure_ascii=False, indent=2))

    if structure:
        print("\nSample structure:")
        print(json.dumps(structure[:5], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    parse_high_level_structure()    