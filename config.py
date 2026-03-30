"""Configuration for pku-event."""

import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "db", "events.db")

API_BASE = "https://xiaobei.pku.edu.cn/api/api_activity"
EVENT_TYPES = ["lecture", "show", "recruitment", "other"]
FETCH_LIMIT = 50  # per type per request

# Web
HOST = "0.0.0.0"
PORT = 8088
