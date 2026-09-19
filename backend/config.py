"""Central configuration for topics, scoring, APIs, and weekly selection."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")
load_dotenv(Path(__file__).resolve().parent / ".env")

CONTACT_EMAIL = os.getenv("CONTACT_EMAIL", "garshasbi.amir86@gmail.com")
APP_NAME = os.getenv("APP_NAME", "6G Telecom")
SITE_URL = os.getenv("SITE_URL", "http://localhost:3000")
TAGLINE = os.getenv(
    "TAGLINE",
    "Weekly papers, industry news, and explainers for researchers, operators, and students.",
)

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    f"sqlite:///{ROOT_DIR / 'data' / 'app.db'}",
)
SECRET_KEY = os.getenv("SECRET_KEY", "change-me-in-production")
TRIGGER_TOKEN = os.getenv("TRIGGER_TOKEN", "")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434")
# Bare name llama3.2 is resolved to an installed tag (e.g. llama3.2:3b) at runtime.
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2")

CORE_API_KEY = os.getenv("CORE_API_KEY", "")
ELSEVIER_API_KEY = os.getenv("ELSEVIER_API_KEY", "")
IEEE_API_KEY = os.getenv("IEEE_API_KEY", "")
SEMANTIC_SCHOLAR_API_KEY = os.getenv("SEMANTIC_SCHOLAR_API_KEY", "")

try:
    from backend.secrets_local import CORE_API_KEY as _CORE
    from backend.secrets_local import ELSEVIER_API_KEY as _ELS
    from backend.secrets_local import IEEE_API_KEY as _IEEE
    CORE_API_KEY = CORE_API_KEY or _CORE
    ELSEVIER_API_KEY = ELSEVIER_API_KEY or _ELS
    IEEE_API_KEY = IEEE_API_KEY or _IEEE
except ImportError:
    pass

SELECTED_COUNT = int(os.getenv("SELECTED_COUNT", "5"))
NEWS_COUNT = int(os.getenv("NEWS_COUNT", "5"))
MEDIA_COUNT = int(os.getenv("MEDIA_COUNT", "2"))
PODCAST_MINUTES = int(os.getenv("PODCAST_MINUTES", "12"))
VIDEO_MINUTES = int(os.getenv("VIDEO_MINUTES", "5"))
RECENT_DAYS = int(os.getenv("RECENT_DAYS", "21"))
FILL_DAYS = int(os.getenv("FILL_DAYS", "90"))
MAX_PER_SOURCE = int(os.getenv("MAX_PER_SOURCE", "15"))
ENABLE_SCHOLAR = os.getenv("ENABLE_SCHOLAR", "false").lower() in {"1", "true", "yes"}
ENABLE_SCHEDULER = os.getenv("ENABLE_SCHEDULER", "false").lower() in {"1", "true", "yes"}
SCHEDULER_DAY = os.getenv("SCHEDULER_DAY", "sun")
SCHEDULER_HOUR = int(os.getenv("SCHEDULER_HOUR", "6"))

USER_AGENT = f"6G-Telecom/2.2 (mailto:{CONTACT_EMAIL})"

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")
ENABLE_LINKEDIN = os.getenv("ENABLE_LINKEDIN", "false").lower() in {"1", "true", "yes"}
LINKEDIN_ACCESS_TOKEN = os.getenv("LINKEDIN_ACCESS_TOKEN", "")
LINKEDIN_AUTHOR_URN = os.getenv("LINKEDIN_AUTHOR_URN", "")

# Topic taxonomy used for scoring, filters, and the Topics page.
TOPICS = {
    "6g-foundations": {
        "label": "6G Foundations",
        "label_fa": "بنیان ۶جی",
        "keywords": ["6g", "sixth generation", "beyond 5g", "b5g", "imt-2030", "next-generation wireless"],
    },
    "terahertz": {
        "label": "Terahertz & Spectrum",
        "label_fa": "تراهرتز و طیف",
        "keywords": ["terahertz", "thz", "sub-thz", "d-band", "sub-terahertz", "spectrum sharing"],
    },
    "isac": {
        "label": "ISAC & Sensing",
        "label_fa": "آی‌سک و حسگری",
        "keywords": ["integrated sensing", "isac", "jcas", "joint communication and sensing", "radar communication"],
    },
    "mimo": {
        "label": "Massive / UM-MIMO",
        "label_fa": "مایمو انبوه / فوق‌انبوه",
        "keywords": ["massive mimo", "ultra-massive mimo", "um-mimo", "beamforming", "holographic mimo"],
    },
    "ris": {
        "label": "RIS & Smart Surfaces",
        "label_fa": "سطح هوشمند و RIS",
        "keywords": ["reconfigurable intelligent surface", "ris", "irs", "intelligent reflecting", "metasurface"],
    },
    "ai-native": {
        "label": "AI-Native Networks",
        "label_fa": "شبکه بومی هوش مصنوعی",
        "keywords": ["ai-native", "machine learning", "deep learning", "llm", "foundation model", "neural network", "federated learning"],
    },
    "edge": {
        "label": "Edge & Cloud",
        "label_fa": "لبه و ابر",
        "keywords": ["edge computing", "mec", "network slicing", "cloud-native", "orchestration"],
    },
    "quantum": {
        "label": "Quantum & Security",
        "label_fa": "کوانتوم و امنیت",
        "keywords": ["quantum", "qkd", "post-quantum", "cybersecurity", "physical layer security"],
    },
    "urllc": {
        "label": "URLLC & Reliability",
        "label_fa": "یوآرال‌ال‌سی و اطمینان",
        "keywords": ["urllc", "ultra-reliable", "low latency", "mission-critical", "reliability"],
    },
    "standards": {
        "label": "Standards & Industry",
        "label_fa": "استاندارد و صنعت",
        "keywords": ["3gpp", "itu", "etsi", "o-ran", "standard", "imt 2030", "release 20"],
    },
}

SEARCH_QUERIES = [
    "6G wireless communication",
    "6G terahertz communication",
    "6G integrated sensing and communication",
    "6G reconfigurable intelligent surface",
    "6G AI-native networks",
    "6G ultra-massive MIMO",
    "6G quantum communication",
    "6G edge computing URLLC",
]

SCORE_WEIGHTS = {
    "topic": 0.38,
    "ideas": 0.22,
    "recency": 0.20,
    "source": 0.12,
    "completeness": 0.08,
}

SOURCE_QUALITY = {
    "ieee": 1.0,
    "nature": 1.0,
    "science": 0.95,
    "acm": 0.9,
    "arxiv": 0.78,
    "openalex": 0.7,
    "semanticscholar": 0.7,
    "crossref": 0.65,
    "elsevier": 0.85,
    "core": 0.55,
    "europepmc": 0.6,
    "rss": 0.5,
    "ieee-spectrum": 0.72,
    "3gpp": 0.8,
    "itu": 0.8,
    "scholar": 0.45,
}

ACADEMIC_FEEDS = [
    ("https://export.arxiv.org/rss/eess.SP", "arxiv"),
    ("https://export.arxiv.org/rss/cs.NI", "arxiv"),
]

INDUSTRY_FEEDS = [
    ("https://spectrum.ieee.org/rss/full", "ieee-spectrum"),
    ("https://www.3gpp.org/ftp/Information/News/rss.xml", "3gpp"),
    ("https://www.itu.int/en/mediacentre/Pages/rss.aspx", "itu"),
]
