import json
import re
from collections import Counter
from pathlib import Path

INPUT_FILES = [
    "data/processed/detail/law_clauses.jsonl",
    "data/processed/detail/law_points.jsonl",
]

# ============================================================
# REGEX ANCHOR PATTERNS
# ============================================================
# Mục tiêu:
# - Chỉ match span hình phạt thật sự
# - Không split bằng dấu phẩy
# - Không match nhầm điều kiện định khung như "thiệt hại tài sản từ..."
# ============================================================

ANCHOR_PATTERNS = [
    # ------------------------------------------------------------
    # 1. PHẠT TÙ - pattern chuẩn
    # Ví dụ:
    # - thì bị phạt tù từ 02 năm đến 07 năm
    # - phạt tù từ 06 tháng đến 03 năm
    # - bị phạt tù từ 01 năm đến 05 năm
    # ------------------------------------------------------------
    r"(?:thì\s+)?(?:bị\s+)?phạt\s+tù\s+từ\s+\d+\s*(?:tháng|năm)\s+đến\s+\d+\s*(?:tháng|năm)",

    # ------------------------------------------------------------
    # 2. PHẠT TÙ - thiếu đơn vị ở min
    # Ví dụ:
    # - thì bị phạt tù từ 10 đến 15 năm
    # - phạt tù từ 01 đến 06 năm
    # ------------------------------------------------------------
    r"(?:thì\s+)?(?:bị\s+)?phạt\s+tù\s+từ\s+\d+\s+đến\s+\d+\s*(?:tháng|năm)",

    # ------------------------------------------------------------
    # 3. PHẠT TÙ - lỗi thiếu chữ "phạt"
    # Ví dụ:
    # - thì bị tù từ 05 năm đến 10 năm
    # ------------------------------------------------------------
    r"(?:thì\s+)?bị\s+tù\s+từ\s+\d+\s*(?:tháng|năm)\s+đến\s+\d+\s*(?:tháng|năm)",

    # ------------------------------------------------------------
    # 4. PHẠT TÙ - lỗi OCR/crawl: "phạt từ từ"
    # Ví dụ:
    # - thì bị phạt từ từ 03 năm đến 07 năm
    # Nghĩa thực tế thường là "phạt tù từ..."
    # ------------------------------------------------------------
    r"(?:thì\s+)?bị\s+phạt\s+từ\s+từ\s+\d+\s*(?:tháng|năm)\s+đến\s+\d+\s*(?:tháng|năm)",

    # ------------------------------------------------------------
    # 5. PHẠT TIỀN - pattern chuẩn
    # Ví dụ:
    # - thì bị phạt tiền từ 10.000.000 đồng đến 50.000.000 đồng
    # - bị phạt tiền từ 100.000.000 đồng đến 500.000.000 đồng
    # ------------------------------------------------------------
    r"(?:thì\s+)?(?:bị\s+)?phạt\s+tiền\s+từ\s+\d{1,3}(?:\.\d{3})+\s*đồng\s+đến\s+\d{1,3}(?:\.\d{3})+\s*đồng",

    # ------------------------------------------------------------
    # 6. CẢI TẠO KHÔNG GIAM GIỮ
    # Ví dụ:
    # - phạt cải tạo không giam giữ đến 03 năm
    # - thì bị phạt cải tạo không giam giữ đến 02 năm
    # ------------------------------------------------------------
    r"(?:thì\s+)?(?:bị\s+)?phạt\s+cải\s+tạo\s+không\s+giam\s+giữ\s+đến\s+\d+\s*(?:tháng|năm)",

    # ------------------------------------------------------------
    # 7. TÙ CHUNG THÂN
    # ------------------------------------------------------------
    r"tù\s+chung\s+thân",

    # ------------------------------------------------------------
    # 8. TỬ HÌNH
    # ------------------------------------------------------------
    r"tử\s+hình",

    # ------------------------------------------------------------
    # 9. CẤM HÀNH NGHỀ / CẤM CHỨC VỤ / CẤM KINH DOANH...
    # Ví dụ:
    # - cấm đảm nhiệm chức vụ, cấm hành nghề hoặc làm công việc nhất định từ 01 năm đến 05 năm
    # - cấm cư trú từ 01 năm đến 05 năm
    # - cấm huy động vốn từ 01 năm đến 03 năm
    # - cấm kinh doanh, cấm hoạt động trong một số lĩnh vực nhất định là từ 01 năm đến 03 năm
    # ------------------------------------------------------------
    r"cấm\s+[^.;:]{0,180}?\s+(?:là\s+)?từ\s+\d+\s*(?:tháng|năm)\s+đến\s+\d+\s*(?:tháng|năm)",

    # ------------------------------------------------------------
    # 10. TỊCH THU TÀI SẢN - hình phạt bổ sung
    # Không match "tịch thu vật, tiền trực tiếp liên quan đến tội phạm"
    # ------------------------------------------------------------
    r"tịch\s+thu\s+(?:một\s+phần\s+hoặc\s+toàn\s+bộ\s+tài\s+sản|tài\s+sản)",

    # ------------------------------------------------------------
    # 11. ĐÌNH CHỈ HOẠT ĐỘNG CÓ THỜI HẠN
    # Ví dụ:
    # - đình chỉ hoạt động có thời hạn từ 06 tháng đến 03 năm
    # - đình chỉ hoạt động từ 01 năm đến 03 năm
    # ------------------------------------------------------------
    r"đình\s+chỉ\s+hoạt\s+động\s+(?:có\s+thời\s+hạn\s+)?(?:là\s+)?từ\s+\d+\s*(?:tháng|năm)\s+đến\s+\d+\s*(?:tháng|năm)",

    # ------------------------------------------------------------
    # 12. ĐÌNH CHỈ HOẠT ĐỘNG VĨNH VIỄN - pattern chuẩn
    # ------------------------------------------------------------
    r"đình\s+chỉ\s+hoạt\s+động\s+vĩnh\s+viễn",

    # ------------------------------------------------------------
    # 13. ĐÌNH CHỈ VĨNH VIỄN TOÀN BỘ HOẠT ĐỘNG - biến thể missed
    # Ví dụ:
    # - bị đình chỉ vĩnh viễn toàn bộ hoạt động
    # ------------------------------------------------------------
    r"đình\s+chỉ\s+vĩnh\s+viễn\s+toàn\s+bộ\s+hoạt\s+động",

    # ------------------------------------------------------------
    # 14. QUẢN CHẾ - hình phạt bổ sung
    # Ví dụ:
    # - người phạm tội còn có thể bị phạt quản chế từ 01 năm đến 05 năm
    # ------------------------------------------------------------
    r"(?:người\s+phạm\s+tội\s+còn\s+có\s+thể\s+)?bị\s+phạt\s+quản\s+chế\s+từ\s+\d+\s*(?:tháng|năm)\s+đến\s+\d+\s*(?:tháng|năm)",
]

COMPILED = [re.compile(p, re.I) for p in ANCHOR_PATTERNS]


def read_jsonl(path):
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


def norm(text):
    return re.sub(r"\s+", " ", text.lower()).strip()


def abstract(s):
    s = norm(s)

    # Money trước duration để tránh làm hỏng số tiền
    s = re.sub(r"\d{1,3}(?:\.\d{3})+\s*đồng", "<MONEY>", s)

    # Dạng chuẩn: 06 tháng, 03 năm
    s = re.sub(r"\d+\s*(?:tháng|năm|ngày)", "<DURATION>", s)

    # Dạng thiếu đơn vị ở min:
    # "từ 10 đến 15 năm" -> "từ <NUM> đến <DURATION>"
    s = re.sub(r"\d+", "<NUM>", s)

    return s


def get_spans(text):
    text = norm(text)
    spans = []

    for rgx in COMPILED:
        for m in rgx.finditer(text):
            spans.append((m.start(), m.end(), m.group()))

    # Remove duplicate / overlapping spans.
    # Nếu 2 regex overlap, giữ span dài hơn xuất hiện trước.
    spans = sorted(spans, key=lambda x: (x[0], -(x[1] - x[0])))

    kept = []
    occupied_until = -1

    for start, end, value in spans:
        if start >= occupied_until:
            kept.append(value)
            occupied_until = end

    return kept


def main():
    pattern_counter = Counter()
    raw_counter = Counter()
    record_with_penalty = 0
    total_spans = 0
    missed_suspects = []

    # Mở rộng từ khóa nghi ngờ để thống kê tiếp các loại còn thiếu.
    suspect_words = re.compile(
        r"phạt|tù|tiền|cải\s+tạo|chung\s+thân|tử\s+hình|"
        r"cấm|tịch\s+thu|đình\s+chỉ|quản\s+chế|trục\s+xuất|cảnh\s+cáo",
        re.I
    )

    for file in INPUT_FILES:
        for rec in read_jsonl(file):
            text = rec.get("text", "")
            spans = get_spans(text)

            if spans:
                record_with_penalty += 1
                total_spans += len(spans)

                for sp in spans:
                    raw_counter[sp] += 1
                    pattern_counter[abstract(sp)] += 1

            elif suspect_words.search(text):
                missed_suspects.append(rec)

    print("records with extracted penalty:", record_with_penalty)
    print("total penalty spans:", total_spans)

    print("\n=== CLEAN ABSTRACT PATTERNS ===")
    for pattern, count in pattern_counter.most_common(80):
        print(f"{count:>4} | {pattern}")

    print("\n=== CLEAN RAW SPANS ===")
    for span, count in raw_counter.most_common(80):
        print(f"{count:>4} | {span}")

    out = Path("data/processed/detail/penalty_missed_suspects.jsonl")
    out.parent.mkdir(parents=True, exist_ok=True)

    with out.open("w", encoding="utf-8") as f:
        for rec in missed_suspects:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    print("\nmissed suspects:", len(missed_suspects))
    print("saved:", out)


if __name__ == "__main__":
    main()