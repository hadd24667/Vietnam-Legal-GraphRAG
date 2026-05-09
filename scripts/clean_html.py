from pathlib import Path
from bs4 import BeautifulSoup
import re

RAW_HTML_PATH = Path("data/raw/blhs_2015.html")
OUTPUT_PATH = Path("data/processed/blhs_full_text.txt")


def normalize_text(text: str) -> str:
    text = text.replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()

def clean_html():
    html = RAW_HTML_PATH.read_text(encoding="utf-8", errors="ignore")
    soup = BeautifulSoup(html, "html.parser")

    for tag in soup(["script", "style", "noscript", "iframe"]):
        tag.decompose()

    dieu_1_anchor = soup.find("a", attrs={"name": "dieu_1"})

    if not dieu_1_anchor:
        raise RuntimeError("Không tìm thấy anchor name='dieu_1' trong HTML.")

    # Lấy parent <p> chứa Điều 1
    start_p = dieu_1_anchor.find_parent("p")

    if not start_p:
        raise RuntimeError("Tìm thấy dieu_1 nhưng không tìm thấy thẻ <p> cha.")

    collected = []

    current = start_p
    while current:
        if current.name == "p":
            text = current.get_text(separator=" ", strip=True)
            text = re.sub(r"\s+", " ", text).strip()

            if text:
                collected.append(text)

        current = current.find_next_sibling()

    text = "\n".join(collected)
    text = normalize_text(text)

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(text, encoding="utf-8")

    print("Clean HTML done.")
    print(f"Input : {RAW_HTML_PATH}")
    print(f"Output: {OUTPUT_PATH}")
    print(f"Length: {len(text):,} characters")
    print("\nPreview:")
    print(text[:2000])


if __name__ == "__main__":
    clean_html()