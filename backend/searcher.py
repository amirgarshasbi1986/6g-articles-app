"""Fetch recent 6G papers from free academic APIs and optional paid keys."""
from __future__ import annotations

import json
import logging
import pathlib
import time
from datetime import datetime, timedelta
from typing import Any, Callable
from urllib.parse import quote_plus

import arxiv
import feedparser
import requests
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from backend.config import (
    ACADEMIC_FEEDS,
    CONTACT_EMAIL,
    CORE_API_KEY,
    ELSEVIER_API_KEY,
    ENABLE_SCHOLAR,
    FILL_DAYS,
    IEEE_API_KEY,
    INDUSTRY_FEEDS,
    MAX_PER_SOURCE,
    RECENT_DAYS,
    SEARCH_QUERIES,
    SEMANTIC_SCHOLAR_API_KEY,
    USER_AGENT,
)
from backend.scoring import score_article
from backend.textutil import normalize_link, parse_date, safe_str

logger = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "application/json",
}


def _record(title, authors, publish_date, link, full_text, source, doi="", category="academic") -> dict[str, Any]:
    return {
        "title": safe_str(title),
        "authors": safe_str(authors)[:500],
        "publish_date": parse_date(publish_date),
        "link": normalize_link(link) or safe_str(link),
        "full_text": safe_str(full_text),
        "source": source,
        "doi": safe_str(doi),
        "category": category,
    }


def arxiv_search(query: str = "6G", max_results: int = MAX_PER_SOURCE) -> list[dict]:
    try:
        client = arxiv.Client()
        search = arxiv.Search(
            query=query,
            max_results=max_results,
            sort_by=arxiv.SortCriterion.SubmittedDate,
            sort_order=arxiv.SortOrder.Descending,
        )
        articles = []
        for result in client.results(search):
            authors = ", ".join(a.name for a in result.authors)
            if len(authors) > 1000:
                authors = authors[:950] + " ... et al."
            articles.append(_record(
                result.title,
                authors,
                result.published,
                result.entry_id,
                result.summary,
                "arxiv",
            ))
        logger.info("arXiv fetched %s articles for '%s'", len(articles), query)
        return articles
    except Exception as exc:
        logger.error("arXiv error for '%s': %s", query, exc)
        return []


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10),
       retry=retry_if_exception_type(requests.exceptions.HTTPError))
def semantic_search(query: str = "6G wireless communication", max_results: int = MAX_PER_SOURCE) -> list[dict]:
    url = "https://api.semanticscholar.org/graph/v1/paper/search"
    params = {
        "query": query,
        "limit": min(max_results, 100),
        "fields": "title,authors,publicationDate,url,abstract,externalIds",
    }
    headers = HEADERS.copy()
    if SEMANTIC_SCHOLAR_API_KEY:
        headers["x-api-key"] = SEMANTIC_SCHOLAR_API_KEY
    try:
        resp = requests.get(url, params=params, timeout=15, headers=headers)
        if resp.status_code == 429:
            logger.warning("Semantic Scholar rate limit for '%s'", query)
            return []
        resp.raise_for_status()
        articles = []
        for paper in resp.json().get("data", []):
            authors = ", ".join(a.get("name", "") for a in paper.get("authors", []))
            ext = paper.get("externalIds") or {}
            doi = ext.get("DOI", "")
            link = paper.get("url") or (f"https://doi.org/{doi}" if doi else "")
            articles.append(_record(
                paper.get("title"),
                authors,
                paper.get("publicationDate"),
                link,
                paper.get("abstract"),
                "semanticscholar",
                doi=doi,
            ))
        logger.info("Semantic Scholar fetched %s articles for '%s'", len(articles), query)
        return articles
    except Exception as exc:
        logger.error("Semantic Scholar error for '%s': %s", query, exc)
        return []


def openalex_search(query: str = "6G wireless", max_results: int = MAX_PER_SOURCE) -> list[dict]:
    """Re-enabled with a polite mailto User-Agent (OpenAlex requires it)."""
    since = (datetime.utcnow() - timedelta(days=FILL_DAYS)).date().isoformat()
    url = "https://api.openalex.org/works"
    params = {
        "search": query,
        "filter": f"from_publication_date:{since}",
        "per-page": min(max_results, 50),
        "sort": "publication_date:desc",
        "mailto": CONTACT_EMAIL,
    }
    try:
        resp = requests.get(url, params=params, headers=HEADERS, timeout=15)
        if resp.status_code == 403:
            logger.warning("OpenAlex 403 — check CONTACT_EMAIL / User-Agent")
            return []
        resp.raise_for_status()
        articles = []
        for item in resp.json().get("results", []):
            authors = ", ".join(
                a.get("author", {}).get("display_name", "")
                for a in item.get("authorships", [])
            )
            doi = (item.get("doi") or "").replace("https://doi.org/", "")
            abstract = _openalex_abstract(item.get("abstract_inverted_index"))
            articles.append(_record(
                item.get("display_name") or item.get("title"),
                authors,
                item.get("publication_date"),
                item.get("doi") or item.get("id"),
                abstract,
                "openalex",
                doi=doi,
            ))
        logger.info("OpenAlex fetched %s articles for '%s'", len(articles), query)
        return articles
    except Exception as exc:
        logger.error("OpenAlex error for '%s': %s", query, exc)
        return []


def _openalex_abstract(inverted: dict | None) -> str:
    if not inverted:
        return ""
    positions: dict[int, str] = {}
    for word, idxs in inverted.items():
        for idx in idxs:
            positions[idx] = word
    return " ".join(positions[i] for i in sorted(positions))


def europepmc_search(query: str = "6G wireless", max_results: int = MAX_PER_SOURCE) -> list[dict]:
    url = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
    params = {
        "query": f"{query} AND (FIRST_PDATE:[{(datetime.utcnow() - timedelta(days=FILL_DAYS)).date()} TO 3000-01-01])",
        "format": "json",
        "pageSize": min(max_results, 25),
        "sort": "P_PDATE_D desc",
    }
    try:
        resp = requests.get(url, params=params, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        articles = []
        for item in resp.json().get("resultList", {}).get("result", []):
            doi = item.get("doi", "")
            link = f"https://doi.org/{doi}" if doi else item.get("fullTextUrlList", {}).get("fullTextUrl", [{}])[0].get("url", "")
            authors = item.get("authorString", "")
            articles.append(_record(
                item.get("title"),
                authors,
                item.get("firstPublicationDate") or item.get("pubYear"),
                link,
                item.get("abstractText"),
                "europepmc",
                doi=doi,
            ))
        logger.info("Europe PMC fetched %s articles for '%s'", len(articles), query)
        return articles
    except Exception as exc:
        logger.error("Europe PMC error for '%s': %s", query, exc)
        return []


def crossref_search(query: str = "6G wireless communication", max_results: int = MAX_PER_SOURCE) -> list[dict]:
    since = (datetime.utcnow() - timedelta(days=FILL_DAYS)).date().isoformat()
    url = "https://api.crossref.org/works"
    params = {
        "query": query,
        "rows": max_results,
        "sort": "published",
        "order": "desc",
        "filter": f"from-pub-date:{since}",
        "mailto": CONTACT_EMAIL,
    }
    try:
        resp = requests.get(url, params=params, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        articles = []
        for item in resp.json().get("message", {}).get("items", []):
            title_list = item.get("title") or []
            title = title_list[0] if title_list else ""
            if not title:
                continue
            authors = ", ".join(
                f"{a.get('family', '')} {a.get('given', '')}".strip()
                for a in item.get("author", []) if a.get("family")
            )
            parts = (item.get("published") or item.get("created") or {}).get("date-parts", [[None]])[0]
            pub = "-".join(str(p) for p in parts if p)
            doi = item.get("DOI", "")
            abstract = re_strip_jats(item.get("abstract", ""))
            articles.append(_record(
                title,
                authors,
                pub,
                item.get("URL") or (f"https://doi.org/{doi}" if doi else ""),
                abstract,
                "crossref",
                doi=doi,
            ))
        logger.info("Crossref fetched %s articles for '%s'", len(articles), query)
        return articles
    except Exception as exc:
        logger.error("Crossref error for '%s': %s", query, exc)
        return []


def re_strip_jats(text: str) -> str:
    import re
    return re.sub(r"<[^>]+>", " ", safe_str(text))


def core_search(query: str = "6G wireless communication", max_results: int = MAX_PER_SOURCE) -> list[dict]:
    try:
        url = "https://api.core.ac.uk/v3/search/works"
        params = {"q": query, "limit": max_results}
        headers = HEADERS.copy()
        if CORE_API_KEY:
            headers["Authorization"] = f"Bearer {CORE_API_KEY}"
        resp = requests.get(url, params=params, headers=headers, timeout=15)
        if resp.status_code == 429:
            logger.warning("CORE rate limit for '%s'", query)
            return []
        resp.raise_for_status()
        articles = []
        for item in resp.json().get("results", []):
            title = item.get("title") or ""
            if not title:
                continue
            authors_list = item.get("authors") or []
            authors = ", ".join(
                a.get("name", "") if isinstance(a, dict) else str(a)
                for a in authors_list
            )
            doi = item.get("doi") or ""
            articles.append(_record(
                title,
                authors,
                item.get("publishedDate"),
                item.get("downloadUrl") or (f"https://doi.org/{doi}" if doi else "https://core.ac.uk"),
                item.get("abstract"),
                "core",
                doi=doi,
            ))
        logger.info("CORE fetched %s articles for '%s'", len(articles), query)
        return articles
    except Exception as exc:
        logger.error("CORE error for '%s': %s", query, exc)
        return []


def sciencedirect_search(query: str = "6G wireless communication", max_results: int = MAX_PER_SOURCE) -> list[dict]:
    if not ELSEVIER_API_KEY:
        return []
    try:
        url = "https://api.elsevier.com/content/search/sciencedirect"
        headers = HEADERS.copy()
        headers["X-ELS-APIKey"] = ELSEVIER_API_KEY
        resp = requests.get(url, params={"query": query, "count": max_results}, headers=headers, timeout=15)
        resp.raise_for_status()
        articles = []
        for item in resp.json().get("search-results", {}).get("entry", []):
            title = item.get("dc:title") or ""
            if not title:
                continue
            authors = ", ".join(a.get("creator", "") for a in item.get("authors", {}).get("author", []))
            doi = (item.get("prism:doi") or "").replace("https://doi.org/", "")
            articles.append(_record(
                title,
                authors,
                item.get("prism:coverDate"),
                f"https://doi.org/{doi}" if doi else "https://sciencedirect.com",
                item.get("dc:description"),
                "elsevier",
                doi=doi,
            ))
        logger.info("ScienceDirect fetched %s articles for '%s'", len(articles), query)
        return articles
    except Exception as exc:
        logger.error("ScienceDirect error for '%s': %s", query, exc)
        return []


def ieee_search(query: str = "6G wireless communication", max_results: int = MAX_PER_SOURCE) -> list[dict]:
    if not IEEE_API_KEY:
        return []
    try:
        url = "https://ieeexploreapi.ieee.org/api/v1/search/articles"
        params = {
            "apikey": IEEE_API_KEY,
            "querytext": query,
            "max_records": max_results,
            "start_record": 1,
            "sort_order": "desc",
            "sort_field": "publication_year",
        }
        resp = requests.get(url, params=params, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        articles = []
        for item in resp.json().get("articles", []):
            title = item.get("title") or ""
            if not title:
                continue
            authors = ", ".join(a.get("full_name", "") for a in item.get("authors", {}).get("authors", []))
            doi = item.get("doi") or ""
            number = item.get("article_number")
            link = f"https://doi.org/{doi}" if doi else (
                f"https://ieeexplore.ieee.org/document/{number}" if number else "https://ieeexplore.ieee.org"
            )
            articles.append(_record(
                title,
                authors,
                item.get("publication_year"),
                link,
                item.get("abstract"),
                "ieee",
                doi=doi,
            ))
        logger.info("IEEE Xplore fetched %s articles for '%s'", len(articles), query)
        return articles
    except Exception as exc:
        logger.error("IEEE Xplore error for '%s': %s", query, exc)
        return []


def scholarly_search(query: str = "6G wireless communication", max_results: int = 10) -> list[dict]:
    if not ENABLE_SCHOLAR:
        return []
    try:
        from scholarly import scholarly
        articles = []
        for i, res in enumerate(scholarly.search_pubs(query)):
            if i >= max_results:
                break
            try:
                authors = ", ".join(res["bib"].get("author", []))
                articles.append(_record(
                    res["bib"].get("title"),
                    authors,
                    res["bib"].get("pub_year"),
                    res.get("eprinturl") or res.get("pub_url") or "",
                    res.get("abstract"),
                    "scholar",
                ))
            except Exception:
                continue
            time.sleep(1)
        logger.info("Google Scholar fetched %s articles for '%s'", len(articles), query)
        return articles
    except Exception as exc:
        logger.error("Google Scholar error for '%s': %s", query, exc)
        return []


def rss_search(feeds, category: str) -> list[dict]:
    articles = []
    for url, source in feeds:
        try:
            feed = feedparser.parse(url)
            for entry in feed.entries[:25]:
                title = entry.get("title", "")
                summary = entry.get("summary", "") or entry.get("description", "")
                blob = f"{title} {summary}".lower()
                if category == "industry":
                    if not any(token in blob for token in ("6g", "terahertz", "imt-2030", "imt 2030", "5g-advanced", "5g advanced", "o-ran", "ris ")):
                        continue
                else:
                    if "6g" not in blob and "terahertz" not in blob and "imt-2030" not in blob:
                        continue
                articles.append(_record(
                    title,
                    entry.get("author", ""),
                    entry.get("published") or entry.get("updated"),
                    entry.get("link", url),
                    summary,
                    source,
                    category=category,
                ))
        except Exception as exc:
            logger.warning("RSS failed for %s: %s", url, exc)
    logger.info("RSS (%s) kept %s items", category, len(articles))
    return articles


def unpaywall_enrich(articles: list[dict]) -> list[dict]:
    for article in articles:
        doi = safe_str(article.get("doi"))
        if not doi or "arxiv" in (article.get("link") or ""):
            continue
        try:
            url = f"https://api.unpaywall.org/v2/{quote_plus(doi)}?email={CONTACT_EMAIL}"
            resp = requests.get(url, timeout=6, headers=HEADERS)
            if resp.status_code == 200:
                oa = (resp.json().get("best_oa_location") or {}).get("url_for_pdf")
                if oa:
                    article["pdf_url"] = oa
        except Exception as exc:
            logger.debug("Unpaywall skip for %s: %s", doi, exc)
    return articles


def _dedupe(articles: list[dict]) -> list[dict]:
    seen = set()
    unique = []
    for article in articles:
        title_key = safe_str(article.get("title")).lower()
        link_key = normalize_link(article.get("link") or "")
        key = title_key or link_key
        if not key or key in seen:
            continue
        seen.add(key)
        unique.append(article)
    return unique


FREE_SOURCES: list[Callable[..., list[dict]]] = [
    arxiv_search,
    semantic_search,
    openalex_search,
    europepmc_search,
    crossref_search,
    core_search,
]
OPTIONAL_SOURCES = [sciencedirect_search, ieee_search, scholarly_search]


def weekly_search() -> list[dict]:
    """Collect, dedupe, score, and keep the most recent relevant candidates."""
    all_articles: list[dict] = []
    for query in SEARCH_QUERIES:
        for fn in FREE_SOURCES + OPTIONAL_SOURCES:
            all_articles.extend(fn(query, max_results=MAX_PER_SOURCE))
            time.sleep(0.4)
    all_articles.extend(rss_search(ACADEMIC_FEEDS, "academic"))

    unique = _dedupe(all_articles)
    now = datetime.now()
    recent_cutoff = (now - timedelta(days=RECENT_DAYS)).date()
    fill_cutoff = (now - timedelta(days=FILL_DAYS)).date()

    for article in unique:
        article.setdefault("category", "academic")
        score_article(article, today=now.date())

    backup_dir = pathlib.Path("backend/backup")
    backup_dir.mkdir(parents=True, exist_ok=True)
    week_num = now.isocalendar()[1]
    backup_path = backup_dir / f"allresult_week_{now.year}-{week_num:02d}.json"
    with open(backup_path, "w", encoding="utf-8") as handle:
        json.dump(unique, handle, indent=2, default=str)
    logger.info("BACKUP: %s unique articles saved to %s", len(unique), backup_path)

    recent = [
        a for a in unique
        if a.get("publish_date") and a["publish_date"] >= recent_cutoff
    ]
    if len(recent) < 25:
        older = [
            a for a in unique
            if a.get("publish_date") and fill_cutoff <= a["publish_date"] < recent_cutoff
        ]
        older.sort(key=lambda x: x.get("relevance_score", 0), reverse=True)
        recent.extend(older[: 40 - len(recent)])

    recent.sort(key=lambda x: x.get("relevance_score", 0), reverse=True)
    recent = unpaywall_enrich(recent[:60])
    logger.info("Fetched %s total, %s unique, kept %s scored candidates", len(all_articles), len(unique), len(recent))
    return recent


def industry_search() -> list[dict]:
    """Industry / standards news, kept separate from the academic desk."""
    items = rss_search(INDUSTRY_FEEDS, "industry")
    now = datetime.now()
    for item in items:
        item["category"] = "industry"
        score_article(item, today=now.date())
    items.sort(key=lambda x: x.get("relevance_score", 0), reverse=True)
    logger.info("Industry desk kept %s items", len(items))
    return items[:40]
