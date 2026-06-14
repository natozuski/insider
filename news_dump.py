import feedparser
import requests
from bs4 import BeautifulSoup
from datetime import datetime, timezone

# Feeds we care about
FEEDS = {
    "BBC (UK only)": "https://feeds.bbci.co.uk/news/uk/rss.xml",
    "CNN (US only)": "http://rss.cnn.com/rss/cnn_us.rss",
    "NBC (US only)": "https://feeds.nbcnews.com/nbcnews/public/us-news"
}

def fetch_article_text(url):
    """
    Download the article HTML and try to pull the main story text.
    We'll try site-specific patterns, then fall back to all <p> tags.
    """
    try:
        html = requests.get(
            url,
            timeout=10,
            headers={"User-Agent": "Mozilla/5.0 (compatible; NathanielNewsBot/1.0)"}
        ).text
    except Exception as e:
        return f"[Could not download article body: {e}]"

    soup = BeautifulSoup(html, "html.parser")
    paragraphs = []

    lower_url = url.lower()

    if "bbc.co" in lower_url:
        # BBC articles often have <div data-component="text-block"><p>...</p></div>
        for block in soup.select('[data-component="text-block"] p'):
            paragraphs.append(block.get_text(strip=True))

    if "cnn.com" in lower_url:
        # CNN: div[itemprop="articleBody"] p
        for p in soup.select('div[itemprop="articleBody"] p'):
            paragraphs.append(p.get_text(strip=True))

    if "nbcnews.com" in lower_url:
        # NBC: div[class*="article-body"] p OR div[data-type="article-body"] p
        for p in soup.select('div.article-body__content p, div[class*="article-body"] p, div[data-type="article-body"] p'):
            paragraphs.append(p.get_text(strip=True))

    # fallback if we didn't catch anything
    if not paragraphs:
        for p in soup.find_all("p"):
            txt = p.get_text(strip=True)
            if txt:
                paragraphs.append(txt)

    # light cleanup
    cleaned = []
    for para in paragraphs:
        if para and not para.lower().startswith("video:"):
            cleaned.append(para)

    return "\n\n".join(cleaned[:200])


def is_relevant(url, source_name):
    """
    Filter logic:
    - BBC: keep everything (feed is UK-only)
    - CNN: keep US-only
    - NBC: keep US-only
    """
    url_lower = url.lower()

    if "bbc" in source_name.lower():
        # We already requested the BBC UK feed, which is UK-only.
        # So: trust the feed, keep everything.
        return True

    if "cnn" in source_name.lower():
        # Keep US-only. Exclude world.
        if "/world/" in url_lower:
            return False
        keep_keywords = [
            "/us/", "/politics/", "/business/", "/health/", "/travel/"
        ]
        return any(k in url_lower for k in keep_keywords)

    if "nbc" in source_name.lower():
        # NBC U.S. focus
        keep_keywords = [
            "/us-news/", "/politics/", "/business/", "/tech/", "/health/"
        ]
        return any(k in url_lower for k in keep_keywords)

    return False


def main():
    all_articles_txt = []
    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ")

    for source_name, feed_url in FEEDS.items():
        feed = feedparser.parse(feed_url)

        all_articles_txt.append(
            f"==================== {source_name} ====================\n"
        )

        count = 0
        for entry in feed.entries:
            url = entry.link
            if not is_relevant(url, source_name):
                continue

            title = entry.title.strip()
            published = getattr(entry, "published", "unknown time")

            body_text = fetch_article_text(url)

            chunk = [
                f"TITLE: {title}",
                f"SOURCE: {source_name}",
                f"URL: {url}",
                f"PUBLISHED: {published}",
                "",
                body_text,
                "\n---\n"
            ]

            all_articles_txt.append("\n".join(chunk))
            count += 1
            if count >= 5:
                break  # grab first ~5 matches per source

        all_articles_txt.append("\n\n")

    final_txt = [
        "DAILY NEWS DUMP",
        f"Generated: {now_utc}",
        "",
        *all_articles_txt
    ]

    with open("daily_news.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(final_txt))

    print("Wrote daily_news.txt with filtered BBC (UK) + CNN/NBC (US).")


if __name__ == "__main__":
    main()
