"""Public website for 6G Newsroom."""
from __future__ import annotations

import glob
import json
import logging
import os
from collections import defaultdict
from functools import wraps
from xml.sax.saxutils import escape

from flask import (
    Flask,
    abort,
    jsonify,
    make_response,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)

from backend.config import ADMIN_PASSWORD, APP_NAME, ROOT_DIR, SECRET_KEY, SITE_URL, TOPICS
from backend.db import ensure_schema, session as db_session
from backend.glossary import TERMS, get_term
from backend.i18n import current_lang, is_rtl, t
from backend.imt2030 import SCENARIOS, match_scenarios
from backend.models import ArticleClick, PodcastPlay, VideoPlay, Vote, WebsiteView
from backend.routes import api, health
from backend.scoring import infer_topics, score_article
from backend.scheduler import init_scheduler
from backend.textutil import article_slug, iso_week

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__, template_folder="templates", static_folder="static")
app.secret_key = SECRET_KEY
app.register_blueprint(api)
app.add_url_rule("/health", "health", health)

BASE_DIR = str(ROOT_DIR)
DB_OK = True


def init_db():
    global DB_OK
    try:
        ensure_schema()
        DB_OK = True
    except Exception as exc:
        logger.warning("Database unavailable, using JSON-only mode: %s", exc)
        DB_OK = False


init_db()
init_scheduler()


def db_call(fn, default=None):
    if not DB_OK:
        return default
    try:
        return fn()
    except Exception as exc:
        logger.warning("DB call failed: %s", exc)
        db_session.rollback()
        return default


def increment_website_view(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        if "website_viewed" not in session:
            def _inc():
                view = db_session.query(WebsiteView).first()
                if not view:
                    view = WebsiteView(view_count=1)
                    db_session.add(view)
                else:
                    view.view_count += 1
                db_session.commit()
            db_call(_inc)
            session["website_viewed"] = True
        return func(*args, **kwargs)
    return wrapper


def total_views() -> int:
    def _get():
        row = db_session.query(WebsiteView).first()
        return row.view_count if row else 0
    return db_call(_get, 0) or 0


def user_id() -> str:
    uid = session.get("user_id") or request.remote_addr or "anon"
    session["user_id"] = uid
    return uid


def is_admin() -> bool:
    return bool(session.get("is_admin"))


def require_admin(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        if not is_admin():
            return redirect(url_for("admin_login", next=request.path))
        return func(*args, **kwargs)
    return wrapper


def load_json(path: str, default=None):
    if default is None:
        default = []
    if not os.path.exists(path):
        return default
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except Exception as exc:
        logger.error("Failed to read %s: %s", path, exc)
        return default


def get_weeks_from_folder(folder: str) -> list[str]:
    folder_path = os.path.join(BASE_DIR, folder)
    if not os.path.isdir(folder_path):
        return []
    weeks = []
    for name in os.listdir(folder_path):
        if name.startswith("20") and "-" in name and os.path.isdir(os.path.join(folder_path, name)):
            weeks.append(name)
    if "main" in os.listdir(folder_path):
        weeks.append("main")
    return weeks


def get_current_week() -> str:
    return iso_week()


def get_latest_week(folder: str = "backend") -> str:
    if folder == "backend":
        weeks = [
            os.path.basename(path).split("articles_week_")[-1].replace(".json", "")
            for path in glob.glob(os.path.join(BASE_DIR, "backend/articles_week_*.json"))
        ]
    elif folder == "news":
        weeks = [
            os.path.basename(path).split("news_week_")[-1].replace(".json", "")
            for path in glob.glob(os.path.join(BASE_DIR, "backend/news_week_*.json"))
        ]
    else:
        weeks = [w for w in get_weeks_from_folder(folder) if w != "main"]
    if weeks:
        weeks.sort(reverse=True)
        return weeks[0]
    return get_current_week()


def article_weeks() -> list[str]:
    weeks = [
        os.path.basename(path).split("articles_week_")[-1].replace(".json", "")
        for path in glob.glob(os.path.join(BASE_DIR, "backend/articles_week_*.json"))
    ]
    weeks.sort(reverse=True)
    return weeks


def news_weeks() -> list[str]:
    weeks = [
        os.path.basename(path).split("news_week_")[-1].replace(".json", "")
        for path in glob.glob(os.path.join(BASE_DIR, "backend/news_week_*.json"))
    ]
    weeks.sort(reverse=True)
    return weeks


def _topic_labels(item: dict) -> list[str]:
    lang = current_lang()
    labels = []
    for slug in item.get("topics") or []:
        meta = TOPICS.get(slug)
        if not meta:
            continue
        labels.append(meta.get("label_fa") if lang == "fa" else meta["label"])
    return labels


def _localized_text(item: dict, en_key: str, fa_key: str) -> str:
    if current_lang() == "fa" and item.get(fa_key):
        return item[fa_key]
    return item.get(en_key) or ""


def _vote_stats(item_type: str, item_id: str, uid: str) -> dict:
    def _q():
        rows = db_session.query(Vote).filter_by(item_type=item_type, item_id=item_id).all()
        likes = sum(1 for r in rows if r.value == 1)
        dislikes = sum(1 for r in rows if r.value == -1)
        mine = next((r.value for r in rows if r.user_session == uid), 0)
        return {"likes": likes, "dislikes": dislikes, "user_vote": mine}
    return db_call(_q, {"likes": 0, "dislikes": 0, "user_vote": 0}) or {"likes": 0, "dislikes": 0, "user_vote": 0}


def enrich_item(item: dict, kind: str = "article") -> dict:
    item = dict(item)
    if not item.get("topics"):
        item["topics"] = infer_topics(item)
    if not item.get("relevance_score"):
        score_article(item)
    item["slug"] = item.get("slug") or article_slug(item.get("title", ""), item.get("link", ""))
    item["topic_labels"] = _topic_labels(item)
    item["category"] = item.get("category") or "academic"
    item.setdefault("operator_takeaway", "")
    if not item["operator_takeaway"] and item.get("summary"):
        item["operator_takeaway"] = "For operators: " + str(item["summary"])[:280]
    item["display_summary"] = _localized_text(item, "summary", "summary_fa")
    item["display_takeaway"] = _localized_text(item, "operator_takeaway", "operator_takeaway_fa")
    points_fa = item.get("key_points_fa") or []
    if isinstance(points_fa, str):
        try:
            points_fa = json.loads(points_fa)
        except json.JSONDecodeError:
            points_fa = []
    points = item.get("key_points") or []
    if isinstance(points, str):
        try:
            points = json.loads(points)
        except json.JSONDecodeError:
            points = [points]
    item["key_points"] = points
    item["display_points"] = points_fa if current_lang() == "fa" and points_fa else points
    item["imt_scenarios"] = match_scenarios(item.get("topics") or [])
    title = item.get("title", "")
    uid = user_id()
    clicks = db_call(lambda: {ac.article_title: ac.click_count for ac in db_session.query(ArticleClick).all()}, {}) or {}
    item["click_count"] = clicks.get(title, 0)
    stats = _vote_stats(kind, title if kind == "article" else str(item.get("id") or title), uid)
    item.update(stats)
    return item


def load_articles(week: str, category: str = "academic") -> list[dict]:
    if category == "industry":
        path = os.path.join(BASE_DIR, f"backend/news_week_{week}.json")
    else:
        path = os.path.join(BASE_DIR, f"backend/articles_week_{week}.json")
    articles = load_json(path, [])
    if not isinstance(articles, list):
        articles = []
    enriched = [enrich_item(a, "article") for a in articles]
    if category == "industry":
        return [a for a in enriched if a.get("category") == "industry"] or enriched
    return [a for a in enriched if a.get("category") != "industry"] or enriched


def load_media(kind: str, week: str) -> tuple[list[dict], str]:
    folder = "videos" if kind == "video" else "podcasts"
    filename = "videos.json" if kind == "video" else "podcasts.json"
    media_week = week
    path = os.path.join(BASE_DIR, folder, week, filename)
    items = load_json(path, [])
    if not items:
        media_week = "main"
        items = load_json(os.path.join(BASE_DIR, folder, "main", filename), [])
    if not isinstance(items, list):
        items = []
    plays = {}
    if kind == "video":
        plays = db_call(lambda: {vp.video_id: vp.play_count for vp in db_session.query(VideoPlay).all()}, {}) or {}
    else:
        plays = db_call(lambda: {pp.podcast_id: pp.play_count for pp in db_session.query(PodcastPlay).all()}, {}) or {}
    uid = user_id()
    for item in items:
        item_id = str(item.get("id") or item.get("title"))
        item["id"] = item_id
        item["play_count"] = plays.get(item_id, 0)
        stats = _vote_stats(kind, item_id, uid)
        item.update(stats)
        item.setdefault("summary_short", item.get("summary", ""))
        item.setdefault("summary_long", item.get("summary") or item.get("summary_short", ""))
    return items, media_week


def load_studio(week: str | None = None) -> dict:
    week = week or get_latest_week("backend")
    path = os.path.join(BASE_DIR, "backend", f"media_briefs_{week}.json")
    payload = load_json(path, None)
    if payload:
        return payload
    latest = load_json(os.path.join(BASE_DIR, "data", "studio_latest.json"), None)
    if latest:
        return latest
    articles = [a for a in load_articles(week) if a.get("selected_for_media")][:2]
    if not articles:
        articles = load_articles(week)[:2]
    from backend.media import build_briefs
    return build_briefs(articles, week)


@app.context_processor
def inject_globals():
    lang = current_lang()
    return {
        "app_name": t("brand"),
        "tagline": t("tagline"),
        "total_views": total_views(),
        "current_week": get_latest_week("backend"),
        "topics_catalog": TOPICS,
        "t": t,
        "lang": lang,
        "rtl": is_rtl(lang),
        "is_admin": is_admin(),
    }


@app.route("/set-lang/<code>")
def set_lang(code):
    if code in ("en", "fa"):
        session["lang"] = code
    return redirect(request.referrer or url_for("dashboard"))


@app.route("/admin", methods=["GET", "POST"])
def admin_login():
    error = ""
    if request.method == "POST":
        password = request.form.get("password", "")
        if ADMIN_PASSWORD and password == ADMIN_PASSWORD:
            session["is_admin"] = True
            return redirect(request.args.get("next") or url_for("studio"))
        error = "Wrong password" if ADMIN_PASSWORD else "Set ADMIN_PASSWORD in .env"
    return render_template("admin_login.html", error=error)


@app.route("/admin/logout")
def admin_logout():
    session.pop("is_admin", None)
    return redirect(url_for("dashboard"))


@app.route("/")
@increment_website_view
def dashboard():
    week = request.args.get("week", get_latest_week("backend"))
    papers = load_articles(week, "academic")[:5]
    news = load_articles(get_latest_week("news") if news_weeks() else week, "industry")[:5]
    videos, video_week = load_media("video", "main")
    podcasts, podcast_week = load_media("podcast", "main")
    return render_template(
        "dashboard.html",
        videos=videos[:2],
        podcasts=podcasts[:2],
        articles=papers,
        news_items=news,
        selected_week=week,
        video_week=video_week,
        podcast_week=podcast_week,
        topic_cards=_topic_counts(),
        scenarios=SCENARIOS,
    )


def _list_items(category: str):
    if category == "industry":
        week = request.args.get("week", get_latest_week("news") if news_weeks() else get_latest_week("backend"))
        weeks = news_weeks() or article_weeks()
    else:
        week = request.args.get("week", get_latest_week("backend"))
        weeks = article_weeks()
    search_term = request.args.get("search", "").lower().strip()
    topic = request.args.get("topic", "").strip()
    items = load_articles(week, category)
    if search_term:
        items = [
            a for a in items
            if search_term in (a.get("title") or "").lower()
            or search_term in (a.get("authors") or "").lower()
            or search_term in (a.get("display_summary") or "").lower()
        ]
    if topic:
        items = [a for a in items if topic in (a.get("topics") or [])]
    items = sorted(items, key=lambda x: (x.get("relevance_score") or 0, x.get("created_at") or ""), reverse=True)
    return items, week, weeks, search_term, topic


@app.route("/articles")
@increment_website_view
def articles():
    items, week, weeks, search_term, topic = _list_items("academic")
    return render_template(
        "articles.html",
        articles=items,
        selected_week=week,
        weeks=weeks,
        search_term=search_term,
        selected_topic=topic,
        desk="academic",
    )


@app.route("/news")
@increment_website_view
def news():
    items, week, weeks, search_term, topic = _list_items("industry")
    return render_template(
        "articles.html",
        articles=items,
        selected_week=week,
        weeks=weeks,
        search_term=search_term,
        selected_topic=topic,
        desk="industry",
    )


@app.route("/articles/<week>/<slug>")
@increment_website_view
def article_detail(week, slug):
    items = load_articles(week, "academic") + load_articles(week, "industry")
    article = next((a for a in items if a.get("slug") == slug), None)
    if not article:
        abort(404)

    def _inc():
        title = article.get("title")
        click = db_session.query(ArticleClick).filter_by(article_title=title).first()
        if not click:
            click = ArticleClick(article_title=title, click_count=1)
            db_session.add(click)
        else:
            click.click_count += 1
        db_session.commit()
        return click.click_count

    article["click_count"] = db_call(_inc, article.get("click_count") or 1)
    others = [a for a in items if a.get("slug") != slug]
    return render_template("article_detail.html", article=article, selected_week=week, other_articles=others)


@app.route("/topics")
@increment_website_view
def topics_page():
    return render_template("topics.html", topic_cards=_topic_counts())


@app.route("/topics/<slug>")
@increment_website_view
def topic_detail(slug):
    if slug not in TOPICS:
        abort(404)
    grouped = []
    for week in article_weeks():
        for article in load_articles(week):
            if slug in (article.get("topics") or []):
                article["week"] = week
                grouped.append(article)
    grouped.sort(key=lambda a: a.get("publish_date") or "", reverse=True)
    topic = dict(TOPICS[slug])
    if current_lang() == "fa":
        topic["label"] = topic.get("label_fa") or topic["label"]
    return render_template("topic_detail.html", topic=topic, topic_slug=slug, articles=grouped)


def _topic_counts() -> list[dict]:
    counts = defaultdict(int)
    for week in article_weeks()[:12]:
        for article in load_json(os.path.join(BASE_DIR, f"backend/articles_week_{week}.json"), []):
            topics = article.get("topics") or infer_topics(article)
            for slug in topics:
                counts[slug] += 1
    cards = []
    lang = current_lang()
    for slug, meta in TOPICS.items():
        label = meta.get("label_fa") if lang == "fa" else meta["label"]
        cards.append({"slug": slug, "label": label, "count": counts.get(slug, 0)})
    return cards


@app.route("/glossary")
@increment_website_view
def glossary():
    return render_template("glossary.html", terms=TERMS)


@app.route("/glossary/<slug>")
@increment_website_view
def glossary_term(slug):
    term = get_term(slug)
    if not term:
        abort(404)
    related = []
    for week in article_weeks()[:8]:
        for article in load_articles(week):
            if slug in (article.get("topics") or []) or slug.replace("-", "") in " ".join(article.get("topics") or []):
                article["week"] = week
                related.append(article)
    return render_template("glossary_term.html", term=term, articles=related[:8])


@app.route("/imt-2030")
@increment_website_view
def imt_page():
    coverage = []
    papers = []
    for week in article_weeks()[:10]:
        papers.extend(load_articles(week))
    for scenario in SCENARIOS:
        matched = [p for p in papers if scenario["slug"] in (p.get("imt_scenarios") or [])]
        coverage.append({"scenario": scenario, "papers": matched[:6], "count": len(matched)})
    return render_template("imt2030.html", coverage=coverage)


@app.route("/videos")
@increment_website_view
def videos():
    week = request.args.get("week", get_latest_week("videos") if get_weeks_from_folder("videos") else "main")
    items, media_week = load_media("video", week)
    weeks = get_weeks_from_folder("videos")
    weeks.sort(reverse=True)
    return render_template("videos.html", videos=items, selected_week=week, weeks=weeks, media_week=media_week)


@app.route("/podcasts")
@increment_website_view
def podcasts():
    week = request.args.get("week", get_latest_week("podcasts") if get_weeks_from_folder("podcasts") else "main")
    items, media_week = load_media("podcast", week)
    weeks = get_weeks_from_folder("podcasts")
    weeks.sort(reverse=True)
    return render_template("podcasts.html", podcasts=items, selected_week=week, weeks=weeks, media_week=media_week)


@app.route("/about")
@increment_website_view
def about():
    return render_template("about.html")


@app.route("/studio")
@require_admin
def studio():
    week = request.args.get("week", get_latest_week("backend"))
    payload = load_studio(week)
    return render_template("studio.html", studio=payload, selected_week=week, weeks=article_weeks())


@app.route("/videos/<week>/<video_id>")
@increment_website_view
def video_detail(week, video_id):
    if video_id.endswith((".mp4", ".pdf")):
        return serve_video_file(week, video_id)
    items, media_week = load_media("video", week)
    video = next((v for v in items if str(v.get("id")) == video_id), None)
    if not video:
        abort(404)
    others = [v for v in items if str(v.get("id")) != video_id]
    return render_template("video_detail.html", video=video, selected_week=week, other_videos=others, media_week=media_week)


@app.route("/podcasts/<week>/<podcast_id>")
@increment_website_view
def podcast_detail(week, podcast_id):
    if podcast_id.endswith((".mp3", ".pdf")):
        return serve_podcast_file(week, podcast_id)
    items, media_week = load_media("podcast", week)
    podcast = next((p for p in items if str(p.get("id")) == podcast_id), None)
    if not podcast:
        abort(404)
    others = [p for p in items if str(p.get("id")) != podcast_id]
    return render_template("podcast_detail.html", podcast=podcast, selected_week=week, other_podcasts=others, media_week=media_week)


@app.route("/videos/<week>/<path:filename>")
def serve_video_file(week, filename):
    directory = os.path.join(BASE_DIR, "videos", week)
    if not os.path.isdir(directory):
        abort(404)
    return send_from_directory(directory, filename)


@app.route("/podcasts/<week>/<path:filename>")
def serve_podcast_file(week, filename):
    directory = os.path.join(BASE_DIR, "podcasts", week)
    if not os.path.isdir(directory):
        abort(404)
    return send_from_directory(directory, filename)


@app.route("/feed.xml")
def feed():
    week = get_latest_week("backend")
    items = load_articles(week)[:20]
    entries = []
    for article in items:
        link = f"{SITE_URL}/articles/{week}/{article['slug']}"
        entries.append(
            f"<item><title>{escape(article.get('title') or '')}</title>"
            f"<link>{escape(link)}</link>"
            f"<description>{escape(article.get('display_summary') or article.get('summary') or '')}</description></item>"
        )
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<rss version="2.0"><channel>'
        f"<title>{escape(APP_NAME)}</title>"
        f"<link>{escape(SITE_URL)}</link>"
        "<description>Weekly 6G papers and industry news.</description>"
        + "".join(entries)
        + "</channel></rss>"
    )
    response = make_response(xml)
    response.headers["Content-Type"] = "application/rss+xml"
    return response


@app.route("/api/increment_play", methods=["POST"])
def increment_play():
    data = request.get_json(silent=True) or {}
    item_type = data.get("type")
    item_id = data.get("id")
    if item_type not in {"video", "podcast"} or not item_id:
        return jsonify({"error": "invalid"}), 400
    Model = VideoPlay if item_type == "video" else PodcastPlay
    attr = "video_id" if item_type == "video" else "podcast_id"

    def _inc():
        play = db_session.query(Model).filter_by(**{attr: item_id}).first()
        if not play:
            play = Model(**{attr: item_id, "play_count": 1})
            db_session.add(play)
        else:
            play.play_count += 1
        db_session.commit()
        return play.play_count

    count = db_call(_inc, 1)
    return jsonify({"count": count, "play_count": count})


@app.route("/api/increment_article_click", methods=["POST"])
def increment_article_click():
    data = request.get_json(silent=True) or {}
    title = data.get("title")
    if not title:
        return jsonify({"error": "title required"}), 400

    def _inc():
        click = db_session.query(ArticleClick).filter_by(article_title=title).first()
        if not click:
            click = ArticleClick(article_title=title, click_count=1)
            db_session.add(click)
        else:
            click.click_count += 1
        db_session.commit()
        return click.click_count

    return jsonify({"count": db_call(_inc, 1)})


@app.route("/api/vote", methods=["POST"])
def vote():
    data = request.get_json(silent=True) or {}
    item_type = data.get("type")
    item_id = data.get("id")
    try:
        value = int(data.get("value"))
    except (TypeError, ValueError):
        return jsonify({"error": "invalid"}), 400
    if item_type not in {"video", "podcast", "article"} or not item_id or value not in (1, -1):
        return jsonify({"error": "invalid"}), 400
    uid = user_id()

    def _vote():
        row = db_session.query(Vote).filter_by(item_type=item_type, item_id=item_id, user_session=uid).first()
        if row and row.value == value:
            db_session.delete(row)
        elif row:
            row.value = value
        else:
            db_session.add(Vote(item_type=item_type, item_id=item_id, user_session=uid, value=value))
        db_session.commit()
        return _vote_stats(item_type, item_id, uid)

    stats = db_call(_vote, {"likes": 1 if value == 1 else 0, "dislikes": 1 if value == -1 else 0, "user_vote": value}) or {}
    stats["like_count"] = stats.get("likes", 0)
    stats["dislike_count"] = stats.get("dislikes", 0)
    stats["my_vote"] = stats.get("user_vote", 0)
    return jsonify(stats)


@app.route("/api/toggle_like", methods=["POST"])
def toggle_like():
    data = request.get_json(silent=True) or {}
    uid = user_id()
    item_type = data.get("type")
    item_id = data.get("id")
    if not item_type or not item_id:
        return jsonify({"error": "invalid"}), 400

    def _vote():
        row = db_session.query(Vote).filter_by(item_type=item_type, item_id=item_id, user_session=uid).first()
        if row and row.value == 1:
            db_session.delete(row)
            liked = False
        else:
            if row:
                row.value = 1
            else:
                db_session.add(Vote(item_type=item_type, item_id=item_id, user_session=uid, value=1))
            liked = True
        db_session.commit()
        stats = _vote_stats(item_type, item_id, uid)
        stats["liked"] = liked
        stats["total"] = stats["likes"]
        stats["like_count"] = stats["likes"]
        stats["dislike_count"] = stats["dislikes"]
        stats["my_vote"] = stats["user_vote"]
        return stats

    return jsonify(db_call(_vote, {"liked": True, "total": 1, "likes": 1, "dislikes": 0, "user_vote": 1, "like_count": 1, "dislike_count": 0, "my_vote": 1}))


@app.errorhandler(404)
def not_found(_e):
    return render_template("404.html"), 404


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "3000")), debug=os.getenv("FLASK_DEBUG", "false").lower() == "true")
