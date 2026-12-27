"""Poll cloneDetector for status updates and collection counts."""

import os
import time
from datetime import datetime, timezone

from pymongo import ASCENDING, MongoClient
from pymongo.errors import PyMongoError
from context import SOURCE_DIR, CHUNK_SIZE

COLLECTIONS = ("files", "chunks", "candidates", "clones")


# Print status updates newer than the last seen ID.
def print_updates(db, last_id):
    # Read in insertion order for the detector's MongoDB-generated ObjectIds.
    query = {} if last_id is None else {"_id": {"$gt": last_id}}
    for update in db.statusUpdates.find(query).sort("_id", ASCENDING):
        print(
            f"[{update.get('timestamp', '?')}] "
            f"[{update.get('stage', '?')}/{update.get('event', '?')}] "
            f"{update.get('message', '')}",
            flush=True,
        )
        last_id = update["_id"]
    return last_id


# Count documents in each detector collection.
def sample_counts(db):
    # Exact counts can be expensive on large collections.
    existing = set(db.list_collection_names())
    return {
        name: db[name].count_documents({}, hint="_id_") if name in existing else 0
        for name in COLLECTIONS
    }


# Find the most recent detector status update.
def latest_status(db):
    return db.statusUpdates.find_one(sort=[("_id", -1)])


# Store a timestamped collection-count sample in MongoDB.
def record_sample(db, previous):
    started = time.monotonic()
    counts = sample_counts(db)
    finished = time.monotonic()
    status = latest_status(db) or {}
    midpoint = (started + finished) / 2
    document = {
        "runId": status.get("runId"),
        "stage": status.get("stage"),
        "counts": counts,
        "timestamp": datetime.now(timezone.utc),
        "intervalMs": None if previous is None else (midpoint - previous) * 1000,
        "countDurationMs": (finished - started) * 1000,
    }
    db.performanceMetrics.insert_one(document)
    print(
        f"[{document['timestamp'].isoformat(timespec='seconds')}] counts {counts} "
        f"stage={document['stage']} intervalMs={document['intervalMs']}",
        flush=True,
    )
    return midpoint


# Run the polling and sampling loop.
def main():
    uri = os.getenv("MONGO_URI", "mongodb://dbstorage:27017")
    database = os.getenv("MONGO_DB", "cloneDetector")
    poll_seconds = float(os.getenv("POLL_SECONDS", "2"))
    count_seconds = float(os.getenv("COUNT_SECONDS", "30"))
    last_id = None
    previous = None
    next_count = 0.0
    print(f"MonitorTool starting for {database}", flush=True)
    print(f"SOURCEDIR={SOURCE_DIR}  CHUNKSIZE={CHUNK_SIZE}", flush=True)

    with MongoClient(uri, serverSelectionTimeoutMS=5000) as client:
        db = client[database]
        try:
            while True:
                try:
                    client.admin.command("ping")
                    last_id = print_updates(db, last_id)
                    if time.monotonic() >= next_count:
                        previous = record_sample(db, previous)
                        next_count = time.monotonic() + count_seconds
                except PyMongoError as exc:
                    print(f"MongoDB error: {exc}; retrying", flush=True)
                time.sleep(poll_seconds)
        except KeyboardInterrupt:
            print("MonitorTool stopped.", flush=True)


if __name__ == "__main__":
    main()
