"""Search the LPIC-1 book index (linux1st.com).

Usage:
    python search.py "query terms" [-k 5]        # top-k chunks (one per chapter max)
    python search.py --chapters <keyword>        # list chapters whose file/title match
    python search.py --page <chapter-file>       # print path to full plain-text page

Scoring: capped-tf BM25 + title/filename topic bonus + phrase-match bonus,
grouped per chapter so one chapter cannot flood the results.
"""
import sys, os, re, json, pickle, math
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
INDEX_FILE = os.path.join(HERE, "index.pkl")
TOKEN_RE = re.compile(r"[a-z0-9_#+./-]{2,}")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# query term expansion: short/VN-ish hints -> english terms used in the book
EXPAND = {
    "phan-vung": ["partition"], "o-cung": ["disk", "filesystem"],
    "nguoi-dung": ["user"], "quyen": ["permission"], "task": ["cron"],
    "mang": ["network"], "ma-thiet-bi": ["ip"], "kernel": ["kernel", "module"],
    "sao-luong": ["backup"], "mat-khau": ["password"], "gia-dinh": [],
}

def load():
    with open(INDEX_FILE, "rb") as f:
        return pickle.load(f)

def tokenize(s):
    return TOKEN_RE.findall(s.lower())

def search(index, query, k=5):
    docs, meta = index["docs"], index["meta"]
    postings, df = index["postings"], index["df"]
    N, avgdl = len(docs), index["avgdl"]
    doc_len, k1, b = index["doc_len"], index["k1"], index["b"]

    raw_terms = sorted(set(tokenize(query)))
    if not raw_terms:
        return []
    terms = set(raw_terms)
    for t in raw_terms:
        terms.update(EXPAND.get(t, []))
    terms = sorted(terms)

    idf = {}
    scores = Counter()          # per chunk BM25 (tf capped)
    TF_CAP = 6                  # stop term-repetition from dominating
    for t in terms:
        plist = postings.get(t)
        if not plist:
            continue
        it = math.log(1 + (N - df[t] + 0.5) / (df[t] + 0.5))
        idf[t] = it
        for did, tf in plist:
            c = min(tf, TF_CAP)
            scores[did] += it * (c * (k1 + 1)) / (c + k1 * (1 - b + b * doc_len[did] / avgdl))

    if not scores:
        return []

    # per-chapter aggregation info cache
    file_of = [m["file"] for m in meta]
    title_toks = {}
    def tt(did):
        if did not in title_toks:
            title_toks[did] = set(tokenize(meta[did]["file"] + " " + meta[did]["title"]))
        return title_toks[did]

    raw_idf_sum = sum(idf.get(t, 0.3) for t in raw_terms) or 1.0

    # best chunk per chapter; chapter score = best-chunk + small bonus if the
    # chapter has several strong chunks (consistent topical coverage)
    best = {}          # file -> (score, did)
    strong_count = Counter()
    for did, bm25 in scores.items():
        f = file_of[did]
        chunk_words = set(tokenize(docs[did]))
        topic = sum(idf.get(t, 0.3) for t in raw_terms
                    if any(t == w or (len(t) > 4 and t in w) for w in tt(did)))
        phrase = sum(1 for i2 in range(len(raw_terms) - 1)
                     if f"{raw_terms[i2]} {raw_terms[i2+1]}" in docs[did].lower())
        final = bm25 + 6.0 * topic / raw_idf_sum + 3.0 * phrase
        strong_count[f] += 1
        if f not in best or final > best[f][0]:
            best[f] = (final, did)

    ranked = sorted(best.values(), reverse=True)
    results = []
    for sc, did in ranked[:k]:
        m = meta[did]
        # trim very long chunks for display
        text = docs[did] if len(docs[did]) < 2500 else docs[did][:2500] + " [...]"
        results.append({"score": round(sc, 2), "title": m["title"], "url": m["url"],
                        "file": m["file"], "text": text})
    return results

def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        sys.exit(1)
    index = load()
    k = 5
    if "-k" in args:
        i = args.index("-k"); k = int(args[i + 1]); del args[i:i + 2]

    if "--page" in args:
        i = args.index("--page")
        fn = re.sub(r"\.txt$", "", args[i + 1].strip("/"))
        print(os.path.join(HERE, "text", fn + ".txt"))
        sys.exit(0)

    if "--chapters" in args:
        pat = " ".join(a for a in args if not a.startswith("--")).lower()
        pats = tokenize(pat)
        for fn, title in sorted(index["chapters"].items()):
            hay = (fn + " " + title).lower()
            if all(t in hay for t in pats):
                print(f"{fn}  ->  {title}")
        sys.exit(0)

    query = " ".join(a for a in args if not a.startswith("--"))
    results = search(index, query, k=k)
    print(json.dumps({"query": query, "results": results}, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()