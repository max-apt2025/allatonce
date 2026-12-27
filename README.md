# All-at-once clone detector

This container run  all at once clone detector over Java files in the Qualitas Corpus. MongoDB stores source files, hashed chunks, candidate groups and expanded clones. A Python monitor records collection counts and displays detector status. A small local web app reads those records. The original clone detector and Qualitas Corpus are found in Mikael's [BigDataAnalytics repository](https://github.com/mickesv/BigDataAnalytics.git). Credit to Mikael for the original implementation and course material. This project adds status logging, monitoring and a web view.

## Project layout

| Path | Purpose |
|---|---|
| `Containers/cljdetector/src/cljdetector/core.clj` | Runs detector stages and emits status events |
| `Containers/cljdetector/src/cljdetector/storage/storage.clj` | MongoDB operations and status inserts |
| `Containers/cljdetector/src/cljdetector/process/` | File preprocessing, chunking and clone expansion |
| `Containers/MonitorTool/monitor.py` | Polls status and stores count samples |
| `Containers/MonitorTool/webapp.py` | Read-only HTTP view of the latest run |
| `Containers/MonitorTool/web/index.html` | HTML rendering and summary table |
| `Containers/MonitorTool/visualize.py` | Timestamp and stage-summary helpers for the web view |
| `Containers/MonitorTool/context.py` | Reads the configured source directory and chunk size |

## changes to the cljdetector

`core.clj` now records stage messages through `status-println` and `ts-println`. And prints to the terminal and calls `storage/addUpdate!` with a UTC timestamp, run ID, message, stage and event. 

`storage.clj` adds `addUpdate!`, which inserts the document into `cloneDetector.statusUpdates`.

## MonitorTool architecture

```text
clone-detector  ── writes files, chunks, candidates, clones ──┐
                ── writes statusUpdates ────────────────────┤
                                                            MongoDB
monitor-tool   ── reads status and counts ────────────────────┤
                ── writes performanceMetrics ────────────────┤
monitor-web    ── reads status and samples ───────────────────┘
                ── serves local HTML and charts
```

MonitorTool uses PyMongo for it's inbuilt mono libraries. It prints new status messages and periodically counts the four collections. MonitorWeb uses the same Python image with a different command. It reads stored data and refreshes the page every 30 seconds. Both services connect to `dbstorage` on the Compose network.

## MongoDB collections

### `statusUpdates`

Example

```javascript
{
  _id: ObjectId("..."),
  timestamp: "2026-12-25T13:04:00.541Z",
  runId: "123456",
  message: "Storing chunks of size 20 ...",
  stage: "chunking",
  event: "stage_started"
}
```

| Field | Description |
|---|---|
| `_id` | MongoDB document identifier |
| `timestamp` | UTC event time, stored as a string |
| `runId` | Associates events with one detector invocation |
| `message` | status of the cljdetector |
| `stage` | Processing step, such as `chunking` |
| `event` | Event type, such as `stage_started`, `stage_completed`, `progress` or `run_completed` |

### `performanceMetrics`

Example

```javascript
{
  _id: ObjectId("..."),
  runId: "123456",
  timestamp: ISODate("2026-12-25T13:05:03Z"),
  stage: "chunking",
  counts: { files: 22634, chunks: 512400, candidates: 0, clones: 0 },
  intervalMs: 30080.8,
  countDurationMs: 120
}
```

| Field | Description |
|---|---|
| `_id` | MongoDB document identifier |
| `runId` | Latest logged run ID when the sample is recorded |
| `timestamp` | UTC sample recording time |
| `stage` | Latest logged stage after counting |
| `counts.files` | Number of stored file documents |
| `counts.chunks` | Number of stored chunk documents |
| `counts.candidates` | Current number of candidate groups |
| `counts.clones` | Number of stored expanded clone groups |
| `intervalMs` | Actual elapsed time between sample midpoints in milliseconds |
| `countDurationMs` | Time spent obtaining the collection counts |

These are raw counts. The counts are read sequentially and can change during a sample. Stage and run ID reflect the latest status event, so a sample near a boundary may cover more than one stage.

## MonitorTool configuration

Configure these environment variables on `monitor-tool` in `all-at-once.yaml`.

| Variable | Compose value | Description |
|---|---|---|
| `POLL_SECONDS` | `2` | Delay between polling loops for status updates |
| `COUNT_SECONDS` | `60` | Delay after a successful count sample |
| `MONGO_URI` | `mongodb://dbstorage:27017` | MongoDB connection URI |
| `MONGO_DB` | `cloneDetector` | Database name |

The detector's `SOURCEDIR` and `CHUNKSIZE` are shared with the monitoring services through YAML . They are displayed as configuration context.

## Run locally

The default source is `/QualitasCorpus/QualitasCorpus-20130901r/Systems` with `CHUNKSIZE=20` .

```bash
docker compose -f all-at-once.yaml up --build -d
```

Follow progress with

```bash
docker compose -f all-at-once.yaml logs -f monitor-tool
```

Open [http://localhost:8081](http://localhost:8081) for monitortool web app.

To view existing results without starting the detector

```bash
docker compose -f all-at-once.yaml up --build -d dbstorage monitor-web
```

## Reading the results

Use the stage boundaries to estimate stage duration. For two samples within the same stage, subtract the earlier count from the later count and divide by elapsed seconds to estimate throughput. Divide elapsed milliseconds by a positive count increase to estimate milliseconds per stored unit. These are interval estimates that include database overhead.

Candidate identification uses an aggregation with `$out`, so candidate counts do not measure its internal progress. During expansion, one clone can consume several candidates. Individual operation timings and CPU usage are not recorded by the current monitor.
