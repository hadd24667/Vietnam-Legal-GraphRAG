# merge_article_type.py
import json
from pathlib import Path

BASE_DIR = Path("data/processed/detail")

ARTICLES_PATH = BASE_DIR / "law_articles.jsonl"
CLASSIFIED_PATH = BASE_DIR / "law_articles_classified.jsonl"
OUTPUT_PATH = BASE_DIR / "law_articles_merged.jsonl"

CLASSIFICATION_FIELDS = [
    "article_type",
    "classification_confidence",
    "classification_source",
    "classification_reason",
    "crime_score",
    "general_score",
    "rule_reasons",
]

def read_jsonl(path):
    rows = []
    with path.open("r", encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as e:
                raise ValueError(f"Invalid JSON at {path}, line {line_no}: {e}")
    return rows

def write_jsonl(path, rows):
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

def main():
    articles = read_jsonl(ARTICLES_PATH)
    classified_rows = read_jsonl(CLASSIFIED_PATH)

    classified_map = {
        row["article_id"]: row
        for row in classified_rows
        if row.get("article_id")
    }

    merged = []
    missing = []

    for article in articles:
        article_id = article.get("article_id")
        classified = classified_map.get(article_id)

        if not classified:
            missing.append(article_id)
            article["article_type"] = "unknown"
            merged.append(article)
            continue

        for field in CLASSIFICATION_FIELDS:
            if field in classified:
                article[field] = classified[field]

        merged.append(article)

    write_jsonl(OUTPUT_PATH, merged)

    print("Done.")
    print(f"Input articles     : {len(articles)}")
    print(f"Classified articles: {len(classified_rows)}")
    print(f"Merged output      : {OUTPUT_PATH}")
    print(f"Missing classified : {len(missing)}")

    if missing:
        print("Missing article_ids:")
        for article_id in missing[:20]:
            print("-", article_id)

if __name__ == "__main__":
    main()