"""Isolated local portfolio demonstration database. Never run live schedulers here."""
from copy import deepcopy
from .settings import *  # noqa: F403

DEMO_NEWS_MODE = True

DATABASES = deepcopy(DATABASES)
DATABASES["default"]["NAME"] = BASE_DIR / "db_demo.sqlite3"

# No real AI requests are needed in demonstration mode.
GEMINI_API_KEY = ""
GEMINI_MODEL = ""

TEMPLATES = deepcopy(TEMPLATES)
TEMPLATES[0]["OPTIONS"]["context_processors"].append(
    "config.settings_demo.demo_news_context"
)


def demo_news_context(request):
    return {"demo_news_mode": True}
