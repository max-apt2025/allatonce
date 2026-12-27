(ns cljdetector.core
  (:require [clojure.string :as string]
            [cljdetector.process.source-processor :as source-processor]
            [cljdetector.process.expander :as expander]
            [cljdetector.storage.storage :as storage]))

(def DEFAULT-CHUNKSIZE 5)
(def source-dir (or (System/getenv "SOURCEDIR") "/tmp"))
(def source-type #".*\.java")

;; Status monitoring: identify this detector invocation. ;;
(defonce run-id (or (System/getenv "RUN_ID") (str (java.util.UUID/randomUUID))))
(def ^:dynamic *status-stage* "startup")
(def ^:dynamic *status-event* "progress")

(defn ts-println [& args]
  ;; Use a UTC timestamp and retain the existing terminal output format. ;;
  (let [timestamp (str (java.time.Instant/now))]
    (println timestamp args)
    (storage/addUpdate! {:timestamp timestamp
                         :runId run-id
                         :message (apply str (interpose " " args))                         
                         :stage *status-stage*
                         :event *status-event*})))

(defn status-println [stage event & args]
  ;; Attach stage metadata to the existing timestamped logger. ;;
  (binding [*status-stage* stage *status-event* event]
    (apply ts-println args)))

(defn maybe-clear-db [args]
  (when (some #{"CLEAR"} (map string/upper-case args))
      (status-println "clear" "stage_started" "Clearing database...")
      (storage/clear-db!)))

(defn maybe-read-files [args]
  (when-not (some #{"NOREAD"} (map string/upper-case args))
    (status-println "reading" "stage_started" "Reading and Processing files...")
    (let [chunk-param (System/getenv "CHUNKSIZE")
          chunk-size (if chunk-param (Integer/parseInt chunk-param) DEFAULT-CHUNKSIZE)
          file-handles (source-processor/traverse-directory source-dir source-type)
          chunks (source-processor/chunkify chunk-size file-handles)]
      (status-println "fileStorage" "stage_started" "Storing files...")
      (storage/store-files! file-handles)
      (status-println "chunking" "stage_started" "Storing chunks of size" chunk-size "...")
      (storage/store-chunks! chunks))))

(defn maybe-detect-clones [args]
  (when-not (some #{"NOCLONEID"} (map string/upper-case args))
    (status-println "candidateIdentification" "stage_started" "Identifying Clone Candidates...")
    (storage/identify-candidates!)
    (status-println "candidateIdentification" "stage_completed" "Found" (storage/count-items "candidates") "candidates")
    (status-println "cloneExpansion" "stage_started" "Expanding Candidates...")
    (expander/expand-clones)))

(defn pretty-print [clones]
  (doseq [clone clones]
    (println "====================\n" "Clone with" (count (:instances clone)) "instances:")
    (doseq [inst (:instances clone)]
      (println "  -" (:fileName inst) "startLine:" (:startLine inst) "endLine:" (:endLine inst)))
    (println "\nContents:\n----------\n" (:contents clone) "\n----------")))

(defn maybe-list-clones [args]
  (when (some #{"LIST"} (map string/upper-case args))
    (status-println "listing" "stage_started" "Consolidating and listing clones...")
    (pretty-print (storage/consolidate-clones-and-source))))



(defn -main
  "Starting Point for All-At-Once Clone Detection
  Arguments:
   - Clear clears the database
   - NoRead do not read the files again
   - NoCloneID do not detect clones
   - List print a list of all clones"
  [& args]

  (maybe-clear-db args)
  (maybe-read-files args)
  (maybe-detect-clones args)
  (maybe-list-clones args)
  (status-println "summary" "stage_started" "Summary")
  ;; Status monitoring: record the final collection counts in statusUpdates.
  (doseq [coll storage/collnames]
    (status-println "summary" "progress" "db contains" (storage/count-items coll) coll))
  (status-println "summary" "run_completed" "Run completed"))
