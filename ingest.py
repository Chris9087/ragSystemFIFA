import json
import os
import re
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup

try:
    import tiktoken
    _ENC = tiktoken.get_encoding("cl100k_base")
    def count_tokens(text):
        return len(_ENC.encode(text))
except ImportError:
    def count_tokens(text):
        return len(text) // 4


# ---------------------------------------------------------------------------
# Source registry
# ---------------------------------------------------------------------------

SOURCES = [
    {
        "id": 1,
        "name": "MetLife Stadium Public Transportation",
        "url": "https://www.metlifestadium.com/plan-your-visit/public-transportation/",
        "slug": "metlife_transportation",
        "type": "policy",
        "fetch_mode": "html",
    },
    {
        "id": 2,
        "name": "NJ TRANSIT Meadowlands Service",
        "url": "https://www.njtransit.com/meadowlands",
        "slug": "njtransit_meadowlands",
        "type": "policy",
        "fetch_mode": "html",
    },
    {
        "id": 3,
        "name": "MetLife Stadium Guest Policies",
        "url": "https://www.metlifestadium.com/plan-your-visit/guest-policies/",
        "slug": "metlife_guest_policies",
        "type": "policy",
        "fetch_mode": "html",
    },
    {
        "id": 4,
        "name": "MetLife Stadium A-Z Guide",
        "url": "https://www.metlifestadium.com/plan-your-visit/a-z-guide/",
        "slug": "metlife_az_guide",
        "type": "policy",
        "fetch_mode": "html",
    },
    {
        "id": 5,
        "name": "MetLife Stadium Parking Information",
        "url": "https://www.metlifestadium.com/plan-your-visit/parking-tailgating/general-event-parking/",
        "slug": "metlife_parking",
        "type": "policy",
        "fetch_mode": "html",
    },
    {
        "id": 6,
        "name": "NJ TRANSIT FIFA World Cup 2026 Information",
        "url": "https://www.njtransit.com/fifa2026",
        "slug": "njtransit_fifa2026",
        "type": "policy",
        "fetch_mode": "html",
    },
    {
        "id": 7,
        "name": "NYC DOT World Cup Transportation Guide",
        "url": "https://www.nyc.gov/html/dot/html/about/worldcup.shtml",
        "slug": "nyc_dot_worldcup",
        "type": "policy",
        "fetch_mode": "html",
    },
    {
        "id": 8,
        "name": "NYC $26 Dining Program Announcement",
        "url": "https://www.nyc.gov/mayors-office/news/2026/05/mayor-mamdani--nyc-tourism--nynj-host-committee-announce-program",
        "slug": "nyc_dining_program",
        "type": "article",
        "fetch_mode": "html",
    },
    {
        "id": 9,
        "name": "Eater New York World Cup Dining Guide",
        "url": "https://ny.eater.com/dining-out-in-ny/411934/world-cup-2026-nyc-new-jersey-where-to-watch-best-restaurants-guide",
        "slug": "eater_ny_dining_guide",
        "type": "article",
        "fetch_mode": "html",
    },
    {
        "id": 10,
        "name": "NJ Transit World Cup Train Tickets",
        "url": "https://njtworldcup.com/ticket/",
        "slug": "njtransit_wc_tickets",
        "type": "policy",
        "fetch_mode": "html",
    },
    {
        "id": 11,
        "name": "Reddit r/nyc Community",
        "url": "https://www.reddit.com/r/nyc/top.json?limit=25&t=month",
        "slug": "reddit_nyc",
        "type": "reddit",
        "fetch_mode": "reddit_json",
    },
]

# Chunking parameters: midpoints of planning.md ranges
CHUNK_PARAMS = {
    "policy":  {"target_tokens": 375, "overlap_tokens": 62},
    "article": {"target_tokens": 575, "overlap_tokens": 100},
    "reddit":  {"target_tokens": 185, "overlap_tokens": 30},
}

DATA_DIR   = Path("data")
RAW_DIR    = DATA_DIR / "raw"
CLEAN_DIR  = DATA_DIR / "clean"
CHUNKS_DIR = DATA_DIR / "chunks"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

# ---------------------------------------------------------------------------
# Boilerplate patterns for cleaning
# ---------------------------------------------------------------------------

_BOILERPLATE = [
    re.compile(r"(?i)^(accept all|reject all|manage)?\s*cookie", re.MULTILINE),
    re.compile(r"(?i)^share\s+(this|on|via)\b", re.MULTILINE),
    re.compile(r"(?i)^(follow us|subscribe|sign up for)\b", re.MULTILINE),
    re.compile(r"(?i)^read more\b", re.MULTILINE),
    re.compile(r"(?i)^skip to (main content|navigation|footer)\b", re.MULTILINE),
    re.compile(r"(?i)^(privacy policy|terms of (use|service)|©|all rights reserved)", re.MULTILINE),
    re.compile(r"(?i)^\s*menu\s*$", re.MULTILINE),
    re.compile(r"(?i)^\s*(home|back|next|previous)\s*$", re.MULTILINE),
    re.compile(r"(?i)^(tweet|like|pin it|email this)\b", re.MULTILINE),
    re.compile(r"(?i)^advertisement\b", re.MULTILINE),
    re.compile(r"(?i)^(log in|sign in|register|create account)\b", re.MULTILINE),
]


# ---------------------------------------------------------------------------
# I/O helpers
# ---------------------------------------------------------------------------

def ensure_dirs():
    for d in [RAW_DIR, CLEAN_DIR, CHUNKS_DIR]:
        d.mkdir(parents=True, exist_ok=True)


def save_text(path: Path, text: str):
    path.write_text(text, encoding="utf-8")


def save_chunks(path: Path, chunks: list):
    path.write_text(json.dumps(chunks, ensure_ascii=False, indent=2), encoding="utf-8")


# ---------------------------------------------------------------------------
# Fetching
# ---------------------------------------------------------------------------

def fetch_html(url: str):
    try:
        resp = requests.get(url, headers=HEADERS, timeout=20)
        resp.raise_for_status()
        return resp.text
    except requests.RequestException as e:
        print(f"  [WARN] fetch failed: {e}")
        return None


def fetch_reddit_json(url: str):
    try:
        resp = requests.get(url, headers=HEADERS, timeout=20)
        resp.raise_for_status()
        data = resp.json()
        posts = data["data"]["children"]
        results = []
        for post in posts:
            p = post["data"]
            if p.get("stickied"):
                continue
            results.append({
                "title":     p.get("title", ""),
                "selftext":  p.get("selftext", ""),
                "url":       p.get("url", ""),
                "score":     p.get("score", 0),
                "permalink": "https://reddit.com" + p.get("permalink", ""),
            })
        return results
    except Exception as e:
        print(f"  [WARN] Reddit fetch failed: {e}")
        return None


# ---------------------------------------------------------------------------
# Extraction and cleaning
# ---------------------------------------------------------------------------

# Structural tags / roles that are never substantive content
_STRIP_TAGS = ["script", "style", "noscript", "svg", "img", "iframe",
               "nav", "header", "footer", "form", "button", "aside"]
_STRIP_ROLES = ["navigation", "banner", "contentinfo", "search", "menu", "menubar"]


def extract_raw_text(html: str) -> str:
    soup = BeautifulSoup(html, "lxml")

    # Remove structural chrome by tag name
    for tag in soup(_STRIP_TAGS):
        tag.decompose()

    # Remove by ARIA role (nav bars, banners, footers that use <div role="...">)
    for el in soup.find_all(attrs={"role": _STRIP_ROLES}):
        el.decompose()

    # Remove by common class/id substrings used for nav, menus, footers, cookie bars
    _CHROME_HINTS = ("nav", "menu", "header", "footer", "cookie", "consent",
                     "breadcrumb", "sidebar", "social", "share", "subscribe",
                     "newsletter", "skip-link", "site-search")
    for el in soup.find_all(True):
        # An earlier decompose() may have detached this node as a descendant.
        if el.decomposed:
            continue
        cls = el.get("class", [])
        if isinstance(cls, str):        # class can come back as a string, not a list
            cls = cls.split()
        ident = " ".join(filter(None, [
            " ".join(cls),
            el.get("id", "") or "",
        ])).lower()
        if ident and any(hint in ident for hint in _CHROME_HINTS):
            el.decompose()

    # Prefer the main content region if the page marks one
    main = soup.find("main") or soup.find(attrs={"role": "main"}) or soup.find("article")
    target = main if main else soup

    return target.get_text(separator="\n", strip=True)


def clean_text(raw: str) -> str:
    lines = raw.splitlines()
    cleaned = []
    seen = set()
    for line in lines:
        line = line.strip()
        if not line or len(line) < 4:
            continue
        if any(p.match(line) for p in _BOILERPLATE):
            continue
        if line in seen:
            continue
        seen.add(line)
        cleaned.append(line)
    text = "\n".join(cleaned)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def format_reddit_posts(posts: list) -> str:
    lines = []
    for i, p in enumerate(posts, 1):
        lines.append(f"--- POST {i} (score: {p['score']}) ---")
        lines.append(f"Title: {p['title']}")
        if p["selftext"] and p["selftext"] not in ("[removed]", "[deleted]"):
            lines.append(f"Body: {p['selftext']}")
        lines.append(f"URL: {p['permalink']}")
        lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Chunking
# ---------------------------------------------------------------------------

def _build_cumulative_tokens(words: list) -> list:
    cumulative = []
    running = 0
    for w in words:
        running += count_tokens(w + " ")
        cumulative.append(running)
    return cumulative


def chunk_text(text: str, source_info: dict) -> list:
    params  = CHUNK_PARAMS[source_info["type"]]
    target  = params["target_tokens"]
    overlap = params["overlap_tokens"]

    words = text.split()
    if not words:
        return []

    cum = _build_cumulative_tokens(words)
    chunks = []
    chunk_idx = 0
    start_word = 0

    while start_word < len(words):
        start_tok = cum[start_word - 1] if start_word > 0 else 0

        # Find end word
        end_word = start_word
        while end_word < len(words) and (cum[end_word] - start_tok) < target:
            end_word += 1

        chunk_words = words[start_word:end_word]
        chunk_str = " ".join(chunk_words)
        token_count = count_tokens(chunk_str)

        if token_count < 10:
            break

        chunks.append({
            "source_url":   source_info["url"],
            "source_name":  source_info["name"],
            "chunk_index":  chunk_idx,
            "text":         chunk_str,
            "token_count":  token_count,
        })
        chunk_idx += 1

        # Advance by (target - overlap) tokens
        step = target - overlap
        new_start = start_word
        step_base = cum[start_word - 1] if start_word > 0 else 0
        while new_start < len(words) and (cum[new_start] - step_base) < step:
            new_start += 1
        if new_start <= start_word:
            new_start = start_word + 1
        start_word = new_start

    return chunks


def chunk_reddit_posts(posts: list, source_info: dict) -> list:
    all_chunks = []
    global_idx = 0
    for post in posts:
        if post["selftext"] and post["selftext"] not in ("[removed]", "[deleted]"):
            post_text = f"{post['title']}\n{post['selftext']}"
        else:
            post_text = f"{post['title']}\n{post['url']}"

        post_source = dict(source_info)
        post_source["url"] = post["permalink"]

        for chunk in chunk_text(post_text, post_source):
            chunk["chunk_index"] = global_idx
            all_chunks.append(chunk)
            global_idx += 1

    return all_chunks


# ---------------------------------------------------------------------------
# Representative chunk printer
# ---------------------------------------------------------------------------

def print_representative_chunks(summary: list):
    categories = [
        ("policy",  "MetLife Stadium Public Transportation",    "metlife_transportation"),
        ("policy",  "NYC DOT World Cup Transportation Guide",       "nyc_dot_worldcup"),
        ("article", "NYC $26 Dining Program Announcement",      "nyc_dining_program"),
        ("article", "Eater New York World Cup Dining Guide",    "eater_ny_dining_guide"),
        ("reddit",  "Reddit r/nyc Community",                   "reddit_nyc"),
    ]

    print("\n" + "=" * 70)
    print("REPRESENTATIVE CHUNKS (one per source category)")
    print("=" * 70)

    for source_type, name, slug in categories:
        chunks_path = CHUNKS_DIR / f"{slug}_chunks.json"
        if not chunks_path.exists():
            print(f"\n[{source_type.upper()}] {name} — file not found, skipped")
            continue
        chunks = json.loads(chunks_path.read_text(encoding="utf-8"))
        if not chunks:
            print(f"\n[{source_type.upper()}] {name} — no chunks produced")
            continue
        chunk = chunks[0]
        preview = chunk["text"][:400]
        if len(chunk["text"]) > 400:
            preview += "..."
        print(f"\n[{source_type.upper()}] {name}")
        print(f"  Chunk #{chunk['chunk_index']} | {chunk['token_count']} tokens")
        print(f"  {preview}")
        print()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    ensure_dirs()
    summary = []

    for source in SOURCES:
        print(f"\n[{source['id']:02d}] {source['name']}")

        # --- Fetch ---
        if source["fetch_mode"] == "reddit_json":
            posts = fetch_reddit_json(source["url"])
            if posts is None:
                print("  [SKIP] fetch failed")
                continue
            raw_text = format_reddit_posts(posts)
        else:
            html = fetch_html(source["url"])
            if html is None:
                print("  [SKIP] fetch failed")
                continue
            raw_text = extract_raw_text(html)

        # --- Save raw ---
        raw_path = RAW_DIR / f"{source['slug']}.txt"
        save_text(raw_path, raw_text)
        print(f"  raw    → {raw_path}  ({count_tokens(raw_text)} tokens)")

        # --- Clean ---
        if source["fetch_mode"] == "reddit_json":
            cleaned = raw_text  # Reddit posts are already structured; just normalize
            cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
        else:
            cleaned = clean_text(raw_text)
        clean_path = CLEAN_DIR / f"{source['slug']}.txt"
        save_text(clean_path, cleaned)
        print(f"  clean  → {clean_path}  ({count_tokens(cleaned)} tokens)")

        # --- Chunk ---
        if source["fetch_mode"] == "reddit_json":
            chunks = chunk_reddit_posts(posts, source)
        else:
            chunks = chunk_text(cleaned, source)

        chunks_path = CHUNKS_DIR / f"{source['slug']}_chunks.json"
        save_chunks(chunks_path, chunks)
        print(f"  chunks → {chunks_path}  ({len(chunks)} chunks)")
        summary.append((source["name"], len(chunks)))

        time.sleep(1)  # polite rate-limiting between fetches

    # --- Summary ---
    print("\n" + "=" * 70)
    print("INGESTION SUMMARY")
    print("=" * 70)
    total = 0
    for name, n in summary:
        print(f"  {n:>4} chunks   {name}")
        total += n
    print(f"  {total:>4} chunks   TOTAL")

    # --- Inspect representative chunks ---
    print_representative_chunks(summary)


if __name__ == "__main__":
    main()
