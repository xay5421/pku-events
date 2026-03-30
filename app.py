"""Flask web app for displaying PKU events."""

from datetime import datetime, timezone, timedelta
from flask import Flask, render_template, request

from config import HOST, PORT
from db_setup import get_db, init_db

app = Flask(__name__)

TYPE_LABELS = {
    "lecture": "讲座",
    "show": "演出",
    "recruitment": "招聘",
    "other": "其他",
}


@app.route("/")
def index():
    event_type = request.args.get("type", "")
    conn = get_db()

    if event_type and event_type in TYPE_LABELS:
        rows = conn.execute(
            "SELECT * FROM events WHERE event_type = ? ORDER BY start_time DESC",
            (event_type,),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM events ORDER BY start_time DESC"
        ).fetchall()
        event_type = ""

    conn.close()

    now = datetime.now(timezone(timedelta(hours=8)))

    return render_template(
        "index.html",
        events=rows,
        type_labels=TYPE_LABELS,
        current_type=event_type,
        now=now,
        total=len(rows),
    )


if __name__ == "__main__":
    init_db()
    app.run(host=HOST, port=PORT, debug=True)
