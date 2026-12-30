import json, glob
for f in glob.glob("data/processed/*.articles.jsonl"):
    rows = [json.loads(l) for l in open(f, encoding="utf-8") if l.strip()]
    n = sorted(len(r["text_context"]) for r in rows)
    print(f, "median:", n[len(n)//2], "max:", n[-1], "over 1500:", sum(x > 1500 for x in n))