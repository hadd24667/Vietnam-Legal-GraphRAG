"""Prepare an offline, arm-masked development review worksheet. No model calls."""

import argparse
import json
import random
import secrets
from pathlib import Path

from .baseline import read_rows
from .release import Release, digest
from .rubric import load_cases


def worksheet(pilot, legacy, out, dependencies=None):
    rows = []
    seen = set()
    panels = [("pilot", pilot), ("legacy", legacy)]
    if dependencies:
        panels.append(("dependencies", dependencies))
    for panel, folder in panels:
        cases = {c["id"]: c for c in load_cases(panel)}
        source = Release(next(iter(cases.values()))["edition"])
        for r in read_rows(folder / "diagnostics.jsonl"):
            if r.get("error"):
                raise ValueError("Resolve provider failure before assigning a review")
            if r["release"] != source.release:
                raise ValueError("Wrong release")
            key = r["id"] + "-" + r["arm"]
            raw = (folder / (key + ".txt")).read_bytes()
            if digest(raw) != r["answer_sha256"]:
                raise ValueError("Answer changed")
            if r["prompt_sha256"] in seen:
                continue
            seen.add(r["prompt_sha256"])
            cites = [source.citation(k) for k in r["paths"]]
            lines = [
                cases[r["id"]]["query"],
                "",
                "Bản nguồn · " + source.edition,
                "",
                "Đầu ra của mô hình, chưa qua thẩm định",
                "",
                "```json",
                raw.decode("utf-8"),
                "```",
                "",
                "Đoạn trích được cung cấp",
                "",
            ]
            for i, c in enumerate(cites, 1):
                where = (
                    f"[trang {c['pages'][0]}]({c['source']})"
                    if "pages" in c
                    else f"dòng {c['lines'][0]}"
                )
                lines.append(f"**[{i}]** `{c['id']}` · {where}  \n{c['text']}\n")
            lines.extend(
                [
                    "- Căn cứ đủ cho từng nhận định [ ]",
                    "- Đúng vị trí, mốc và điều kiện [ ]",
                    "- Trả lời đủ ý hoặc từ chối có căn cứ [ ]",
                    "- Lỗi nghiêm trọng, căn cứ bổ sung và ghi chú …",
                    "",
                ]
            )
            rows.append((key, "\n".join(lines)))
    seed = secrets.randbits(64)
    random.Random(seed).shuffle(rows)
    body = [
        "# Phiếu đánh giá độc lập · dữ liệu phát triển",
        (
            "Các câu trả lời dưới đây do mô hình tạo ra và chỉ dùng để kiểm thử. "
            "Đánh giá theo đúng bản nguồn ghi ở từng câu. Bản lưu trong kho chưa xác thực. "
            "Chấm độc lập và ghi rõ điểm chưa đủ bằng chứng. Không suy ra luật áp dụng hiện nay.\n"
        ),
    ]
    keymap = {}
    for n, (key, entry) in enumerate(rows, 1):
        code = f"R{n:02d}"
        keymap[code] = key
        body.append("## " + code + "\n\n" + entry)
    out.mkdir(parents=True, exist_ok=False)
    (out / "review.vi.md").write_bytes("\n".join(body).encode())
    (out / "key.json").write_bytes(
        json.dumps({"seed": seed, "mapping": keymap}, indent=2).encode()
    )
    print(len(rows), "masked records in", out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pilot", type=Path)
    parser.add_argument("legacy", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--dependencies", type=Path)
    args = parser.parse_args()
    worksheet(args.pilot, args.legacy, args.destination, args.dependencies)
