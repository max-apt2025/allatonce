"""Minimal read-only web view of the latest detector run."""

import json
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from pymongo import MongoClient
from pymongo.errors import PyMongoError
from visualize import parse_time, stage_rows
from context import SOURCE_DIR, CHUNK_SIZE

WEB = Path(__file__).parent / "web"
STAGES = {
    "fileStorage": "files",
    "chunking": "chunks",
    "candidateIdentification": "candidates",
    "cloneExpansion": "clones",
}


# Load the latest run and prepare chart and table data.
def report_data(db):
    latest = db.statusUpdates.find_one({"runId": {"$type": "string"}}, sort=[("_id", -1)])
    if not latest:
        return {"runId": None, "charts": {}, "rows": [],
                "sourceDir": SOURCE_DIR, "chunkSize": CHUNK_SIZE}
    run_id = latest["runId"]
    query = {"runId": run_id}
    events = list(db.statusUpdates.find(query, {"_id": 0}).sort("_id", 1))
    samples = list(db.performanceMetrics.find(query, {"_id": 0}).sort("timestamp", 1))
    starts = {}
    ends = {}
    final_counts = {}
    charts = {stage: [] for stage in STAGES}
    previous_stage = None
    for event in events:
        stage = event.get("stage")
        timestamp = parse_time(event["timestamp"])
        if event.get("event") == "stage_started":
            if previous_stage:
                ends[previous_stage] = timestamp
            starts[stage] = timestamp
            previous_stage = stage
        match = re.fullmatch(r"db contains (\d+) (files|chunks|clones)", event.get("message", ""))
        if match:
            final_counts[match.group(2)] = int(match.group(1))
        # Candidate identification publishes its result when aggregation finishes.
        match = re.fullmatch(r"Found (\d+) candidates", event.get("message", ""))
        if match and "candidateIdentification" in starts:
            elapsed = (timestamp - starts["candidateIdentification"]).total_seconds()
            charts["candidateIdentification"].append(
                {"seconds": elapsed, "count": int(match.group(1)), "source": "status result"}
            )

    for sample in samples:
        stage = sample.get("stage")
        if stage in STAGES and stage in starts:
            elapsed = (parse_time(sample["timestamp"]) - starts[stage]).total_seconds()
            if elapsed >= 0:
                charts[stage].append({"seconds": elapsed, "count": sample["counts"][STAGES[stage]],
                                      "source": "sample"})
    # Add final totals for stages that may have finished between samples.
    for stage in ("fileStorage", "chunking", "cloneExpansion"):
        unit = STAGES[stage]
        if stage not in starts or unit not in final_counts:
            continue
        end = ends.get(stage)
        if end:
            charts[stage].append({"seconds": (end - starts[stage]).total_seconds(),
                                  "count": final_counts[unit], "source": "summary total"})
            charts[stage].sort(key=lambda point: point["seconds"])
    return {"runId": run_id, "charts": charts, "rows": stage_rows(events, samples),
            "sourceDir": SOURCE_DIR, "chunkSize": CHUNK_SIZE}


# Start the local HTTP server and MongoDB client.
def main():
    uri = os.getenv("MONGO_URI", "mongodb://dbstorage:27017")
    port = int(os.getenv("WEB_PORT", "8000"))
    with MongoClient(uri, serverSelectionTimeoutMS=5000) as client:
        db = client[os.getenv("MONGO_DB", "cloneDetector")]

        # Handle HTTP requests for the page and its data.
        class Handler(BaseHTTPRequestHandler):
            # Serve the HTML page or the JSON report.
            def do_GET(self):
                if self.path == "/":
                    body = (WEB / "index.html").read_bytes()
                    content_type = "text/html; charset=utf-8"
                elif self.path == "/data":
                    try:
                        body = json.dumps(report_data(db)).encode()
                    except PyMongoError:
                        self.send_error(503, "MongoDB unavailable")
                        return
                    content_type = "application/json"
                else:
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        with ThreadingHTTPServer(("0.0.0.0", port), Handler) as server:
            print(f"Web view listening on port {port}", flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass


if __name__ == "__main__":
    main()
