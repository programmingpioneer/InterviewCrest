"""Single source of original editorial articles and curated references."""
import json
from pathlib import Path

EDITORIAL = json.loads(Path(__file__).with_name("editorial_articles.json").read_text(encoding="utf-8"))
