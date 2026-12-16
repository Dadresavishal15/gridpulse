# Troubleshooting

| Symptom | Check and recovery |
| --- | --- |
| EIA authentication fails | Edit the ignored `.env` using the key sent by EIA. Retry the same backfill range after correcting it. |
| Source returns 429 | The client retries and honours Retry-After. Inspect local logs and run narrower ranges if the source continues to throttle. |
| Date range has gaps | Inspect the coverage JSON and corresponding raw payloads and quarantine records. A completed chunk can contain source gaps. |
| Incremental run requires a watermark | Run the historical backfill or explicitly start incremental ingestion at an earlier date. |
| Spark Java gateway fails | Set JAVA_HOME to Java 17 and check that two local worker threads and the workspace can start. The Compose worker supplies the recommended Linux runtime. |
| Warehouse connection fails | Compare the PostgreSQL process or container port to `POSTGRES_PORT`. Keep the local password in `.env` and run dbt debug. |
| S3 integration fails | Verify the endpoint, bucket and credentials in the selected execution environment. The pipeline reports the selected backend. |
| dbt reports stale or missing demand | Inspect the freshness and continuity warnings against the historical or incremental window, then run coverage. Constraint violations need correction before rebuilding. |
| Forecasting omits a region | The final seven days and sufficient preceding training history must be contiguous. Inspect demand coverage. |
| Power BI has no rows or fails refresh | Confirm `export` succeeded. Set the correct absolute export folder or PostgreSQL parameters and refresh in Power BI Desktop. |
| Airflow DAG fails | Inspect the failed task logs and its run report. Resume after restoring the affected dependency. Clear failed tasks when downstream work has not run. |
