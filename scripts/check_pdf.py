from pathlib import Path
import pymupdf

for f in Path("data/raw").glob("*.pdf"):
    doc = pymupdf.open(f)
    page = doc[len(doc) // 2]
    text = page.get_text()
    print(f.name, "images:", len(page.get_images()), "chars:", len(text.strip()),
          "arabic:", sum("\u0600" <= c <= "\u06ff" for c in text))