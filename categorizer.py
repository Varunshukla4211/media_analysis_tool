# import os
# import json
# from urllib.parse import urlparse
# from dotenv import load_dotenv
# from google import genai
# from google.genai import types
# from model import SessionLocal, Client, MediaGlossary, Article
# import time
# import random


# load_dotenv()

# api_key = os.getenv("GEMINI_API_KEY")
# if not api_key:
#     raise ValueError("GEMINI_API_KEY not found in .env file!")

# client_ai = genai.Client(api_key=api_key)
# MODEL_NAME = "gemini-3.8-flash"


# def extract_domain(url: str) -> str:
#     """Extracts clean domain like 'cincodias.elpais.com' from a URL."""
#     try:
#         netloc = urlparse(url).netloc.lower()
#         return netloc.replace("www.", "")
#     except Exception:
#         return "unknown"


# def analyze_article_with_gemini(client_name: str, raw_article: dict, glossary_entry: dict | None) -> dict:
#     """
#     Sends one article to Gemini and enforces all exact Ballesteros PDF rules.
#     Returns structured JSON in Spanish.
#     """
#     glossary_hint = ""
#     if glossary_entry:
#         glossary_hint = (
#             f"Known glossary entry for this domain: "
#             f"Medio='{glossary_entry['media_outlet']}', "
#             f"Marca='{glossary_entry['brand']}', "
#             f"País='{glossary_entry['country']}', "
#             f"TIER={glossary_entry['tier']}."
#         )

#     prompt = f"""
# You are an expert legal media monitoring analyst for Ballesteros Comunicación de Litigios in Spain.
# Analyze the following news item for the client: "{client_name}".

# Article details:
# - Raw Title: {raw_article['raw_title']}
# - Source Name: {raw_article['source_name']}
# - Source URL: {raw_article['source_url']}
# - Snippet / Lead: {raw_article['snippet']}
# {glossary_hint}

# Return ONLY valid JSON matching these exact rules (ALL text values MUST be in Spanish):
# 1. "is_opinion": boolean. true if this is an opinion column, editorial, letter to the editor, or commentary; false if informative (news, report, interview, feature).
# 2. "media_outlet": string. Parent media masthead (e.g., "El País", "El Confidencial").
# 3. "brand": string. Specific sub-brand if applicable (e.g., "Cinco Días" for El País, "Vanitatis" for El Confidencial). If there is no distinct sub-brand, repeat the parent media_outlet name.
# 4. "country": string. Country of origin of the media outlet in Spanish (e.g., "España", "Reino Unido", "Estados Unidos").
# 5. "tier": integer (1, 2, or 3). 1 = top national/international prestige media, 2 = relevant regional/specialized media, 3 = minor/local/niche media.
# 6. "headline_es": string. The exact headline translated into natural Spanish (remove the trailing "- Source Name" if present).
# 7. "journalist": string. Follow strictly:
#    - If the piece mentions a news agency (EFE, Europa Press, Reuters, AFP, etc.), return the agency name (e.g., "EFE").
#    - If produced by AI, return "IA".
#    - If unsigned, signed as newsroom, or signed with the outlet name itself, return "Redacción".
#    - Otherwise return the journalist's full name.
# 8. "relevance": string. MUST be EXACTLY either "Objeto de la noticia" or "Tangencial":
#    - "Objeto de la noticia" if "{client_name}" appears in the headline, subheading, or main photo focus.
#    - "Tangencial" if mentioned only inside the body text.

# Output ONLY the JSON object with keys:
# is_opinion, media_outlet, brand, country, tier, headline_es, journalist, relevance.
# """

#     response = client_ai.models.generate_content(
#         model=MODEL_NAME,
#         contents=prompt,
#         config=types.GenerateContentConfig(
#             response_mime_type="application/json",
#             temperature=0.1,
#         ),
#     )

#     return json.loads(response.text)


# def process_and_save_articles(client_id: int, raw_articles: list[dict]) -> tuple[int, int]:
#     """
#     Analyzes raw articles, updates the growing MediaGlossary, and saves new Article rows.
#     Returns (saved_count, skipped_count).
#     """
#     db = SessionLocal()
#     saved = 0
#     skipped = 0

#     try:
#         db_client = db.query(Client).filter(Client.id == client_id).first()
#         if not db_client:
#             raise ValueError(f"Client ID {client_id} not found.")

#         for raw in raw_articles:
#             # Skip duplicates already saved for this client
#             exists = (
#                 db.query(Article)
#                 .filter(Article.client_id == client_id, Article.url == raw["url"])
#                 .first()
#             )
#             if exists:
#                 skipped += 1
#                 continue

#             domain = extract_domain(raw["source_url"] or raw["url"])
#             glossary = db.query(MediaGlossary).filter(MediaGlossary.domain == domain).first()
#             glossary_dict = (
#                 {
#                     "media_outlet": glossary.media_outlet,
#                     "brand": glossary.brand,
#                     "country": glossary.country,
#                     "tier": glossary.tier,
#                 }
#                 if glossary
#                 else None
#             )

#             # Call Gemini
#             data = analyze_article_with_gemini(db_client.name, raw, glossary_dict)

#             # Auto-grow the MediaGlossary if this domain is new
#             if not glossary and domain != "unknown":
#                 glossary = MediaGlossary(
#                     domain=domain,
#                     media_outlet=data.get("media_outlet", raw["source_name"] or domain),
#                     brand=data.get("brand", raw["source_name"] or domain),
#                     country=data.get("country", "España"),
#                     tier=int(data.get("tier", 2)),
#                 )
#                 db.add(glossary)
#                 db.flush()

#             article = Article(
#                 client_id=client_id,
#                 year=raw["year"],
#                 pub_date=raw["pub_date"],
#                 media_outlet=data.get("media_outlet", raw["source_name"]),
#                 brand=data.get("brand", raw["source_name"]),
#                 country=data.get("country", "España"),
#                 tier=int(data.get("tier", 2)),
#                 headline=data.get("headline_es", raw["raw_title"]),
#                 url=raw["url"],
#                 journalist=data.get("journalist", "Redacción"),
#                 relevance=data.get("relevance", "Tangencial"),
#                 snippet=raw["snippet"],
#                 is_opinion=bool(data.get("is_opinion", False)),
#             )
#             db.add(article)
#             db.commit()
#             saved += 1

#         return saved, skipped
#     finally:
#         db.close()

import os
import json
import time
import random
from urllib.parse import urlparse
from dotenv import load_dotenv
from google import genai
from google.genai import types
from model import SessionLocal, Client, MediaGlossary, Article

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    raise ValueError("GEMINI_API_KEY not found in .env file!")

client_ai = genai.Client(api_key=api_key)

# Try primary model first, then fallback models if Google's servers are overloaded
FALLBACK_MODELS = [
   "gemini-3.5-flash-lite",
    "gemini-3.6-flash",
    "gemini-3.8-flash",
]


def call_gemini_with_retry(prompt: str, config) -> str:
    """Retries on 503/high-demand errors with exponential backoff and falls back to other models."""
    last_error = None
    for model_name in FALLBACK_MODELS:
        for attempt in range(3):
            try:
                response = client_ai.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=config,
                )
                return response.text
            except Exception as e:
                last_error = e
                err_text = str(e)
                if (
                    "503" in err_text
                    or "UNAVAILABLE" in err_text
                    or "high demand" in err_text.lower()
                ):
                    wait_seconds = (2 ** attempt) + random.uniform(0.5, 1.5)
                    time.sleep(wait_seconds)
                else:
                    # Non-capacity error (e.g., invalid key), stop retrying immediately
                    raise e
    raise last_error


def extract_domain(url: str) -> str:
    """Extracts clean domain like 'cincodias.elpais.com' from a URL."""
    try:
        netloc = urlparse(url).netloc.lower()
        return netloc.replace("www.", "")
    except Exception:
        return "unknown"


def analyze_article_with_gemini(
    client_name: str, raw_article: dict, glossary_entry: dict | None
) -> dict:
    """
    Sends one article to Gemini and enforces all exact Ballesteros PDF rules.
    Returns structured JSON in Spanish.
    """
    glossary_hint = ""
    if glossary_entry:
        glossary_hint = (
            f"Known glossary entry for this domain: "
            f"Medio='{glossary_entry['media_outlet']}', "
            f"Marca='{glossary_entry['brand']}', "
            f"País='{glossary_entry['country']}', "
            f"TIER={glossary_entry['tier']}."
        )

    prompt = f"""
You are an expert legal media monitoring analyst for Ballesteros Comunicación de Litigios in Spain.
Analyze the following news item for the client: "{client_name}".

Article details:
- Raw Title: {raw_article['raw_title']}
- Source Name: {raw_article['source_name']}
- Source URL: {raw_article['source_url']}
- Snippet / Lead: {raw_article['snippet']}
{glossary_hint}

Return ONLY valid JSON matching these exact rules (ALL text values MUST be in Spanish):
1. "is_opinion": boolean. true if this is an opinion column, editorial, letter to the editor, or commentary; false if informative (news, report, interview, feature).
2. "media_outlet": string. Parent media masthead (e.g., "El País", "El Confidencial").
3. "brand": string. Specific sub-brand if applicable (e.g., "Cinco Días" for El País, "Vanitatis" for El Confidencial). If there is no distinct sub-brand, repeat the parent media_outlet name.
4. "country": string. Country of origin of the media outlet in Spanish (e.g., "España", "Reino Unido", "Estados Unidos").
5. "tier": integer (1, 2, or 3). 1 = top national/international prestige media, 2 = relevant regional/specialized media, 3 = minor/local/niche media.
6. "headline_es": string. The exact headline translated into natural Spanish (remove the trailing "- Source Name" if present).
7. "journalist": string. Follow strictly:
   - If the piece mentions a news agency (EFE, Europa Press, Reuters, AFP, etc.), return the agency name (e.g., "EFE").
   - If produced by AI, return "IA".
   - If unsigned, signed as newsroom, or signed with the outlet name itself, return "Redacción".
   - Otherwise return the journalist's full name.
8. "relevance": string. MUST be EXACTLY either "Objeto de la noticia" or "Tangencial":
   - "Objeto de la noticia" if "{client_name}" appears in the headline, subheading, or main photo focus.
   - "Tangencial" if mentioned only inside the body text.

Output ONLY the JSON object with keys:
is_opinion, media_outlet, brand, country, tier, headline_es, journalist, relevance.
"""

    raw_text = call_gemini_with_retry(
        prompt=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.1,
        ),
    )

    return json.loads(raw_text)


def process_and_save_articles(
    client_id: int, raw_articles: list[dict]
) -> tuple[int, int]:
    """
    Analyzes raw articles, updates the growing MediaGlossary, and saves new Article rows.
    Returns (saved_count, skipped_count).
    """
    db = SessionLocal()
    saved = 0
    skipped = 0

    try:
        db_client = db.query(Client).filter(Client.id == client_id).first()
        if not db_client:
            raise ValueError(f"Client ID {client_id} not found.")

        for raw in raw_articles:
            # Skip duplicates already saved for this client
            exists = (
                db.query(Article)
                .filter(Article.client_id == client_id, Article.url == raw["url"])
                .first()
            )
            if exists:
                skipped += 1
                continue

            domain = extract_domain(raw["source_url"] or raw["url"])
            glossary = (
                db.query(MediaGlossary)
                .filter(MediaGlossary.domain == domain)
                .first()
            )
            glossary_dict = (
                {
                    "media_outlet": glossary.media_outlet,
                    "brand": glossary.brand,
                    "country": glossary.country,
                    "tier": glossary.tier,
                }
                if glossary
                else None
            )

            # Call Gemini (now with auto-retry and fallback)
            data = analyze_article_with_gemini(db_client.name, raw, glossary_dict)

            # Auto-grow the MediaGlossary if this domain is new
            if not glossary and domain != "unknown":
                glossary = MediaGlossary(
                    domain=domain,
                    media_outlet=data.get("media_outlet", raw["source_name"] or domain),
                    brand=data.get("brand", raw["source_name"] or domain),
                    country=data.get("country", "España"),
                    tier=int(data.get("tier", 2)),
                )
                db.add(glossary)
                db.flush()

            article = Article(
                client_id=client_id,
                year=raw["year"],
                pub_date=raw["pub_date"],
                media_outlet=data.get("media_outlet", raw["source_name"]),
                brand=data.get("brand", raw["source_name"]),
                country=data.get("country", "España"),
                tier=int(data.get("tier", 2)),
                headline=data.get("headline_es", raw["raw_title"]),
                url=raw["url"],
                journalist=data.get("journalist", "Redacción"),
                relevance=data.get("relevance", "Tangencial"),
                snippet=raw["snippet"],
                is_opinion=bool(data.get("is_opinion", False)),
            )
            db.add(article)
            db.commit()
            saved += 1

        return saved, skipped
    finally:
        db.close()