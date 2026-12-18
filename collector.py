import urllib.parse
import requests
from bs4 import BeautifulSoup
from datetime import datetime
from email.utils import parsedate_to_datetime


def fetch_google_news_rss(query: str, language: str = "es", country: str = "ES", max_results: int = 20):
    """
    Fetches public news items (including paywalled headlines/snippets) from Google News RSS.
    Skips social media because Google News indexes news publications only.
    """
    encoded_query = urllib.parse.quote(query)
    rss_url = (
        f"https://news.google.com/rss/search?"
        f"q={encoded_query}&hl={language}&gl={country}&ceid={country}:{language}"
    )

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
    }
    response = requests.get(rss_url, headers=headers, timeout=15)
    response.raise_for_status()

    soup = BeautifulSoup(response.content, "xml")
    items = soup.find_all("item")[:max_results]

    results = []
    for item in items:
        title = item.title.text.strip() if item.title else ""
        link = item.link.text.strip() if item.link else ""
        pub_date_raw = item.pubDate.text.strip() if item.pubDate else ""
        source_tag = item.find("source")
        source_name = source_tag.text.strip() if source_tag else ""
        source_url = source_tag.get("url", "") if source_tag else ""

        # Extract plain-text snippet from description HTML
        desc_html = item.description.text if item.description else ""
        snippet = BeautifulSoup(desc_html, "html.parser").get_text(" ", strip=True)

        # Parse publication date cleanly
        try:
            pub_date = parsedate_to_datetime(pub_date_raw).date()
        except Exception:
            pub_date = datetime.utcnow().date()

        results.append({
            "raw_title": title,
            "url": link,
            "pub_date": pub_date,
            "year": pub_date.year,
            "source_name": source_name,
            "source_url": source_url,
            "snippet": snippet,
        })

    return results


if __name__ == "__main__":
    # Quick test
    sample = fetch_google_news_rss('"Iberdrola"', max_results=3)
    for idx, art in enumerate(sample, 1):
        print(f"{idx}. [{art['pub_date']}] {art['source_name']} -> {art['raw_title']}")