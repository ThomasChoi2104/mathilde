import os
from flask import Flask, jsonify, render_template, request

from tracker import ParliamentTracker, TrackerError

app = Flask(__name__)
tracker = ParliamentTracker()


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/health")
def health():
    return jsonify({"status": "ok"})


@app.get("/api/search")
def search():
    topic = (request.args.get("topic") or "").strip()
    if len(topic) < 2 or len(topic) > 120:
        return jsonify({"error": "Topic must be between 2 and 120 characters."}), 400
    try:
        return jsonify(tracker.search(topic))
    except TrackerError as exc:
        return jsonify({"error": str(exc)}), 502


@app.get("/api/latest")
def latest():
    try:
        return jsonify(tracker.latest())
    except TrackerError as exc:
        return jsonify({"error": str(exc)}), 502


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "10000")), debug=os.getenv("FLASK_DEBUG") == "1")
