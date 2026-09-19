"""IMT-2030 usage-scenario tracker. Map papers by topic slugs."""
from __future__ import annotations

SCENARIOS = [
    {
        "slug": "immersive",
        "name": "Immersive communication",
        "name_fa": "ارتباط غوطه‌ور",
        "topics": ["terahertz", "mimo", "ris"],
        "en": "Very high data rate and capacity for XR, holography-class media, and dense indoor hotspots.",
        "fa": "نرخ و ظرفیت خیلی بالا برای واقعیت گسترش‌یافته، رسانه شبه‌هولوگرافیک و نقاط شلوغ داخلی.",
    },
    {
        "slug": "massive",
        "name": "Massive communication",
        "name_fa": "ارتباط انبوه",
        "topics": ["edge", "ai-native"],
        "en": "Huge numbers of devices — sensors, tags, industrial IoT — with efficient signalling.",
        "fa": "شمار بسیار زیاد دستگاه — حسگر، برچسب، اینترنت اشیا صنعتی — با نشانه‌دهی کم‌هزینه.",
    },
    {
        "slug": "hrllc",
        "name": "Hyper reliable and low-latency",
        "name_fa": "فوق‌قابل‌اطمینان و کم‌تأخیر",
        "topics": ["urllc"],
        "en": "Tighter than 5G URLLC for safety-critical and industrial control loops.",
        "fa": "سخت‌گیرانه‌تر از یوآرال‌ال‌سی نسل پنج برای حلقه‌های کنترل صنعتی و ایمنی.",
    },
    {
        "slug": "ubiquitous",
        "name": "Ubiquitous connectivity",
        "name_fa": "اتصال همه‌جا",
        "topics": ["6g-foundations", "standards"],
        "en": "Coverage including rural, maritime, and non-terrestrial (NTN) layers.",
        "fa": "پوشش شامل روستا، دریا و لایه غیرزمینی (ان‌تی‌ان).",
    },
    {
        "slug": "ai-comm",
        "name": "AI and communication",
        "name_fa": "هوش مصنوعی و ارتباط",
        "topics": ["ai-native", "edge"],
        "en": "Learning as a first-class network function: training, inference, and distributed AI traffic.",
        "fa": "یادگیری به‌عنوان تابع اصلی شبکه: آموزش، استنتاج و ترافیک هوش مصنوعی توزیع‌شده.",
    },
    {
        "slug": "isac",
        "name": "Integrated sensing and communication",
        "name_fa": "حس و ارتباط یکپارچه",
        "topics": ["isac", "terahertz"],
        "en": "The radio both connects and measures the physical world.",
        "fa": "رادیو هم وصل می‌کند و هم جهان فیزیکی را اندازه می‌گیرد.",
    },
]


def match_scenarios(topics: list[str]) -> list[str]:
    topics = set(topics or [])
    return [s["slug"] for s in SCENARIOS if topics & set(s["topics"])]
