# all-at-once clone detector monitortool

Package of all at once clone detector with Monitor tool for database performance and storage metricss. MongoDB stores source files, hashed chunks, candidate groups and expanded clones. A Python monitor tool records collection counts and displays detector status. A small local web app reads those records. The original clone detector and Qualitas Corpus are found in Mikael's [BigDataAnalytics repository](https://github.com/mickesv/BigDataAnalytics.git). Credit to Mikael for the original implementation and course material. This project adds status logging, monitoring and a web view.

## container layout

| Path | Purpose |
|---|---|
| `Containers/cljdetector/src/cljdetector/core.clj` | Runs detector stages and emits status events |
| `Containers/cljdetector/src/cljdetector/storage/storage.clj` | MongoDB collections and status inserts |
| `Containers/cljdetector/src/cljdetector/process/` | File preprocessing, chunking and clone expansion |
| `Containers/MonitorTool/monitor.py` | Polls status and stores count samples |
| `Containers/MonitorTool/webapp.py` | Read-only HTTP view of the latest run metrics |
| `Containers/MonitorTool/web/index.html` | HTML rendering and summary table |
| `Containers/MonitorTool/visualize.py` | Timestamp and stage-summary helpers for the web view |
| `Containers/MonitorTool/context.py` | Reads the configured source directory and chunk size |

## changes to the cljdetector

In order to start moitoring some changes have to be made to the clone detector. `core.clj` records stage messages through `status-println` and `ts-println`. And prints to the terminal and calls `storage/addUpdate!` with a UTC timestamp, run ID, message, stage and event. 

`storage.clj` adds `addUpdate!` collection , which inserts the document into `cloneDetector.statusUpdates`.

## monitortool architecture

```text
clone-detector  ── writes files, chunks, candidates, clones ──┐
                ── writes statusUpdates ────────────────────┤
                                                            MongoDB
monitor-tool   ── reads status and counts ────────────────────┤
                ── writes performanceMetrics ────────────────┤
monitor-web    ── reads status and samples ───────────────────┘
                ── serves local HTML and charts
```
## execution flow
```text
Start
  ↓
Connect to MongoDB
  ↓
Read statusUpdates
  ↓
Check sampling interval
  ↓
Count collections when due
  ↓
Store performanceMetrics
  ↓
Wait and repeat
```

MonitorTool uses PyMongo for it's inbuilt mono libraries. It prints new status messages and periodically counts the four collections. MonitorWeb uses the same Python image with a different command. It reads stored data and refreshes the page every 30 seconds. Both services connect to `dbstorage` on the Compose network.

## mongoDB collections

### `statusUpdates`
Records when processing stages start and finish. Track detector events and messages. Record final collection count and run summary.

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
periodically record counts of files, chunks, candidates and clones. Measuring processing over time. Provide data for monitoring and progress estimates.

Example

```javascript
  {
    _id: ObjectId('6b2fe67b04362d90f3d63053'),
    runId: '37676b40-b439-4832-a962-c67d6da5d2b4',
    stage: 'chunking',
    counts: { files: 72674, chunks: 393700, candidates: 0, clones: 0 },
    timestamp: ISODate('2026-12-26T16:08:27.517Z'),
    intervalMs: 60118.62617249972,
    countDurationMs: 40.60112499973911
  }
```

| Field | Description |
|---|---|
| `_id` | MongoDB document identifier |
| `runId` | Latest logged run ID when the sample is recorded |
| `stage` | Latest logged stage after counting |
| `counts.files` | Number of stored file documents |
| `counts.chunks` | Number of stored chunk documents |
| `counts.candidates` | Current number of candidate groups |
| `counts.clones` | Number of stored expanded clone groups |
| `timestamp` | UTC sample recording time |
| `intervalMs` | Actual elapsed time between sample midpoints in milliseconds |
| `countDurationMs` | Time spent obtaining the collection counts |

## monitortool configuration

 environment variables on `monitor-tool` in `all-at-once.yaml`.

| Variable | Compose value | Description |
|---|---|---|
| `POLL_SECONDS` | `2` | Delay between polling loops for status updates |
| `COUNT_SECONDS` | `60` | Delay after a successful count sample |
| `MONGO_URI` | `mongodb://dbstorage:27017` | default MongoDB connection URI |
| `MONGO_DB` | `cloneDetector` | Database name |

The detector's `SOURCEDIR` and `CHUNKSIZE` are shared with the monitoring services through YAML . They are displayed as configuration context.

## execute locally

run corpusgetter image here [BigDataAnalytics repository](https://github.com/mickesv/BigDataAnalytics.git) and mount it on `qc-volume`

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

