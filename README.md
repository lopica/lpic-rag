# LPIC-1 Book Search Tool

Local full-text search (BM25) over https://linux1st.com/ — Jadi's free LPIC 1
book covering exam objectives for **LPIC-1 101-500** and **102-500**.

## Files
- `pages/*.html` — raw downloaded pages (44 chapters)
- `text/*.txt`   — cleaned plain text per chapter
- `index.pkl`    — BM25 inverted index (built by build_index.py)
- `crawl.py`     — re-download all pages from linux1st.com
- `build_index.py` — rebuild index + text files (run after crawl)
- `search.py`    — query the index

## Usage
```bash
python search.py "query terms" [-k 5]   # top chunks, one per chapter
python search.py --chapters <keyword>   # find chapters by file/title keyword
python search.py --page <chapter-file.html>  # path to full plain-text chapter
```

## Scoring notes
- Capped-tf BM25 (tf clipped at 6) so repeated generic words can't dominate.
- Bonus for query terms in the chapter filename/title (topic navigation).
- Bonus for literal multi-word phrase matches.
- Results are grouped per chapter to avoid one chapter flooding results.

An agent skill that auto-triggers on LPIC questions is installed at
`~/.agents/skills/lpic1-book/SKILL.md`.