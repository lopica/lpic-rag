"""Build a BM25 search index over the linux1st.com LPIC-1 book pages."""
import os, re, json, html as htmllib, math, pickle
from collections import Counter

PAGES_DIR = "pages"
INDEX_FILE = "index.pkl"

def extract_text(raw: str) -> tuple[str, str]:
    """Return (title, body_text) from a pelican page."""
    m = re.search(r"<h1>(.*?)</h1>", raw, re.S) or re.search(r"<title>(.*?)</title>", raw, re.S)
    title = htmllib.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip() if m else ""
    # isolate main content area
    m = re.search(r'<div[^>]*class="[^"]*article-content[^"]*"[^>]*>(.*)', raw, re.S)
    if not m:
        m = re.search(r"<article.*?</article>", raw, re.S)
    body = m.group(1) if m else raw
    # cut off trailing page furniture (footer/nav) if article-content matched greedily
    for marker in ['<footer', '<div id="sidebar"', '<div class="sidebar"']:
        idx = body.find(marker)
        if idx != -1:
            body = body[:idx]
    # keep some structure: headings -> markers, paragraphs -> breaks
    body = re.sub(r"<li[^>]*>", "\n- ", body, flags=re.I)
    body = re.sub(r"</(?:p|div|li|h[1-6]|pre|tr)>", "\n\n", body, flags=re.I)
    body = re.sub(r"<h([1-6])[^>]*>", lambda m: "\n" + "#" * int(m.group(1)) + " ", body, flags=re.I)
    body = re.sub(r"</h[1-6]>", "\n", body, flags=re.I)
    body = re.sub(r"<pre[^>]*>", "\n```\n", body, flags=re.I)
    body = re.sub(r"</pre>", "\n```\n", body, flags=re.I)
    body = re.sub(r"<br\s*/?>", "\n", body, flags=re.I)
    body = re.sub(r"<[^>]+>", " ", body)
    body = htmllib.unescape(body)
    body = re.sub(r"[ \t]+", " ", body)
    body = re.sub(r"\n{3,}", "\n\n", body).strip()
    return title or "(untitled)", body

def chunk_text(text: str, target_words=180):
    """Split text into chunks of roughly target_words words, on paragraph boundaries."""
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks, cur = [], []
    wc = 0
    for p in paras:
        cur.append(p)
        wc += len(p.split())
        if wc >= target_words:
            chunks.append("\n\n".join(cur))
            cur, wc = [], 0
    if cur:
        chunks.append("\n\n".join(cur))
    return [c for c in chunks if len(c.split()) > 5]

TOKEN_RE = re.compile(r"[a-z0-9_#+./-]{2,}")

def tokenize(s):
    toks = TOKEN_RE.findall(s.lower())
    # also index sub-tokens of compound terms like grub-install -> grub install
    out = []
    for t in toks:
        out.append(t)
        parts = re.split(r"[._/-]", t)
        if len(parts) > 1 and any(parts):
            out.extend(p for p in parts if len(p) >= 2)
    return out

def main():
    docs, meta = [], []   # flat list of chunk texts; meta[i] = {file,title,url}
    chapter_index = {}     # file -> title
    for fn in sorted(os.listdir(PAGES_DIR)):
        if not fn.endswith(".html"): continue
        raw = open(os.path.join(PAGES_DIR, fn), encoding="utf-8", errors="replace").read()
        title, body = extract_text(raw)
        chapter_index[fn] = title
        url = "https://linux1st.com/" + fn
        for ch in chunk_text(body):
            docs.append(ch)
            meta.append({"file": fn, "title": title, "url": url})

    # build inverted index (BM25 okapi parameters)
    N = len(docs)
    df = Counter()
    postings = {}          # term -> list of (doc_id, tf)
    doc_len = [0]*N
    for i, d in enumerate(docs):
        toks = tokenize(d)
        doc_len[i] = len(toks)
        tf = Counter(toks)
        seen = set()
        for t, c in tf.items():
            postings.setdefault(t, []).append((i, c))
            if t not in seen:
                df[t] += 1; seen.add(t)
    avgdl = sum(doc_len)/N

    index = {
        "docs": docs, "meta": meta, "postings": postings,
        "df": dict(df), "doc_len": doc_len, "avgdl": avgdl,
        "chapters": chapter_index,
        "k1": 1.5, "b": 0.75,
    }
    with open(INDEX_FILE, "wb") as f:
        pickle.dump(index, f)

    # also save plain text per page for full-page reading
    os.makedirs("text", exist_ok=True)
    for fn in sorted(os.listdir(PAGES_DIR)):
        if not fn.endswith(".html"): continue
        raw = open(os.path.join(PAGES_DIR, fn), encoding="utf-8", errors="replace").read()
        title, body = extract_text(raw)
        open(os.path.join("text", fn.replace(".html", ".txt")), "w", encoding="utf-8").write(f"# {title}\n\n{body}")

    print(f"indexed {N} chunks from {len(chapter_index)} chapters")

if __name__ == "__main__":
    main()