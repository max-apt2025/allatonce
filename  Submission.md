# **All at Once Clone Detector Submission**

# **1**

**Answer:** I did not run the entire corpus, the process stuck after 72 minutes of execution. I suspect it was during the clone identification and expansion, MongoDB groups chunks by their hashes, and large aggregations have encountered memory limitations.

Data storage is the main limitation halting the cljdetector to complete. Data processing is not the main issue here, the docker desktop logs show a maximum of 2 CPUs were utilized during the whole process.

Instead I ran the `cljdetector` on "netbeans" with `CHUNKSIZE` 20\. And a second run on a partial corpus with systems having file size less than 100 MB.

Run on netbeans is to understand the base performance metrics and compare with the second run.

## **Potential modifications to avoid data storage issues:**

* Processing files in smaller batches to reduce memory consumption.  
* Indexing the database columns to optimize the candidate expansion.  
* Separate runs using `NOCLONEID` and `NOREAD` variables.

# **2**

## 2a: Is the time to generate chunks constant or does it vary with the number of already generated chunks? Please explain with the help of the implemented algorithm why this is an expected result (or why it is not expected).

**Answer:** For both runs the number of stored chunks increases linearly with time. This suggests that previously generated chunks do not significantly affect the overall output during the runs.

This is expected given the `CHUNKSIZE`, hashing algorithm and the MongoDB performance.

## 2b: Is the time to generate clone candidates constant or does it vary with the number of already generated candidates? Please explain with the help of the implemented algorithm why this is an expected result (or why it is not expected).

**Answer:** Candidate identification mainly depends on the number of input chunks, both results show that candidates appear near the end because MongoDB writes the aggregation results at completion.

Both graphs show zero candidates for most of the processing time, but a sharp incline. This is expected because MongoDB publishes the results at the end of completion.

## 2c: Is the time to expand clone candidates constant or does it vary with the number of already expanded clones or the number of remaining candidates? Please explain with the help of the implemented algorithm why this is an expected result (or why it is not expected).

**Answer:** For two runs the clone expansion time varies, the lines are linear with time in the initial phase, with a small bump at the end. To gain more insight I ran netbeans with `CHUNKSIZE=10` [netbeans10](https://github.com/max-apt2025/allatonce/blob/main/netbeans10.pdf). This is to gain more understanding at grain during the expansion, from this run it is evident that clones are stored faster at the end of the expansion, suggesting that more clones are stored per second during the later stages.

This is because the candidate collection generally becomes smaller, searching through fewer candidates allowing the expansion to become faster.

## 2d: What is the average clone size? How can this be used to predict progress during the expansion phase?

**Answer:** To calculate this metric from the collected performancemetrics logs is not possible. From the dbstorage clones collection each clone has a startline and endline this gives a clone size \= end line \- startline \+ 1\. I have taken a sample of the first 700 clone groups, transformed the results into a straight table and made an approximate calculation, from this the average clone size in lines is 89\.

## 2e: What is the average number of chunks per file? How can this be used to predict progress during the read/chunkify/identify candidates stages?

Answer: From the statusupdates collection the average chunks per file \= total chunks by total files processed.

For the partial corpus run the average is 96 chunks per file.

The average depends on the file length and chunk size.

* Chunking: Estimated total chunks \= total files × average chunks per file.

# **3**

Please make a sample of the raw data of your statistics accessible (either as an appendix to your report or via a linked web page). The first 100-odd lines of statistics is sufficient.

Answer: Attached performancemetricslog file, this is a raw extract from MongoDB performance metrics collection written by monitor-tool, pools status and stores count samples.

The log length depends on the `COUNT_SECONDS`, for this run it is set to 60 seconds. For small corpus it can be adjusted in the all-at-once.yaml, changing COUNT\_SECONDS adds more overhead on mongoDB.

# **4**

Please upload your code for the modified cljDetector and your MonitorTool (zip the whole folders with the Containers. Please remember to also include the yaml-file used to start your application). Please highlight any modifications you have made in cljDetector to make it easier for us to review your submission.

Answer: Container packages are attached, available in git [allatonce](https://github.com/max-apt2025/allatonce.git)

Modifications to cljdetector and implementation of monitortool explanation given in the video.