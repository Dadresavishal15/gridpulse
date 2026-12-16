# GridPulse interview guide

## 30-second introduction

I built GridPulse to analyze regional U.S. electricity demand, renewable generation and weather. Python preserves public source responses and isolates invalid rows. Spark creates typed Parquet, PostgreSQL stores the hourly facts, and dbt builds data-tested marts. I compare three demand forecasting models on chronological holdouts and expose the results through Power BI and local Airflow workflows.

## Two-minute walkthrough

I request EIA electricity and Open-Meteo weather in UTC date chunks. Each extraction has an audit row. Invalid records retain their original content in quarantine, and successful batches establish checkpoints for replay. PySpark converts the validated Bronze records to typed Parquet and reconciles duplicate region-hours by extraction version. I use PostgreSQL primary keys and transaction-scoped upserts to keep repeated loads safe. dbt joins actual demand and weather, aggregates daily energy, and calculates renewable share with an explicit denominator. Forecasting uses seven-day chronological holdouts. The model selection comes from validation, while the final test measures performance on later observations. Power BI imports Gold tables or CSVs. The repository tracks precisely which live and fixture checks have run.

## Code walkthrough

| Module | Explain in an interview |
| --- | --- |
| config.py | Loads YAML and ignored local environment settings |
| api.py | Retries transient HTTP errors and archives the successful body before decoding |
| sources.py | Applies EIA filters and pagination, and maps Open-Meteo column arrays to rows |
| bulk.py | Imports official EIA balance files with source column lineage and checksums |
| validation.py | Validates range, UTC timestamp, region, unit and measurement values |
| ingest.py | Groups observations into chunks, archives source and Bronze, and writes quarantine |
| state.py | Commits extraction status and checkpoint together in SQLite |
| storage.py | Implements one put/get contract for local files and S3 |
| spark_job.py | Applies a schema, converges revisions by window rank and writes Silver |
| warehouse.py | Applies migrations, copies audit data and performs transactional upserts |
| forecast.py | Builds features, scores rolling splits and persists forecasts and evaluations |
| coverage.py | Joins expected UTC hours to observations and compresses gaps into ranges |
| reporting.py | Runs dbt and analytics and creates atomic exports and verification reports |
| cli.py | Exposes stages, backfill and incremental commands |
| airflow/dags/gridpulse.py | Orchestrates scheduled and manual runs through the same stages |
| powerbi/model.py and build_project.py | Generate semantic model, Power Query and PBIR visuals |

## Questions and model answers

1. **What business question does GridPulse answer?** It shows how regional electricity demand, generation mix and nearby weather vary, and measures which model forecasts demand most accurately.
2. **Why use EIA?** Its grid monitor reports hourly balancing-authority demand, day-ahead targets and generation by source.
3. **Why use Open-Meteo?** It exposes hourly historical gridded temperature, humidity, precipitation, wind and irradiance.
4. **How were regions chosen?** The project covers CISO, ERCO, MISO, NYIS and PJM through their published respondent codes.
5. **Does one weather coordinate describe a whole region?** It is a city proxy. A larger region can contain weather patterns the selected grid point misses.
6. **How are date ranges represented?** Commands accept UTC dates with inclusive starts and exclusive ends. The source adapter converts those to the API's filter format.
7. **What is the hour-ending convention?** The observation timestamp identifies the end of its consumption or generation interval.
8. **How is MW different from MWh?** MW is power. MWh is energy. Over an hour, 100 MWh implies 100 MW average power.
9. **How do you avoid DST bugs?** Store UTC keys and derive local hour and weekday for charts. Distinct fall-back hours retain separate UTC timestamps.
10. **Why keep source responses?** They make it possible to audit records and reparse archived inputs after correcting transformation code.
11. **What is Bronze?** It holds validated record envelopes with extraction identity and the original record. Raw archives receive complete response bodies.
12. **What is Silver?** It is the typed, deduplicated Spark Parquet snapshot.
13. **What is Gold?** Business-ready dbt outputs support consumption, generation, weather and model performance reporting.
14. **Why use Spark on a small dataset?** It demonstrates schemas, windowed revision reconciliation and columnar partitioned outputs on a single machine.
15. **What partition columns are used?** Bronze object paths use source, dataset, region and chunk date. Silver partitions use dataset and UTC year.
16. **Why use Parquet?** A columnar format preserves typed data and makes projected reads efficient.
17. **What is idempotency?** Replaying a successful input leads to the same source fact grain. Matching primary keys update existing rows.
18. **What is a watermark?** It records the highest completed end-exclusive chunk date for a particular backend, dataset and region.
19. **When does the watermark advance?** The coordinator writes Bronze and quarantine first, then commits batch status and checkpoint together.
20. **How does a backfill resume?** It looks up successful ranges in SQLite and retries only incomplete chunks for the same date partitioning.
21. **Why re-read recent observations?** Source agencies can publish revisions. The lookback rereads recent hours and the warehouse applies version-aware upserts.
22. **How are rate limits handled?** The HTTP client retries 429 and selected transient errors using exponential delays and Retry-After.
23. **What happens when a response changes shape?** Envelope validation fails the batch. Raw bytes remain available, and the watermark remains behind the failed chunk.
24. **How do you quarantine a row?** Save the original source record with its extraction batch identifier and rejection reason.
25. **How do you model data gaps?** Compute expected hours explicitly and report missing ranges. Available SQL aggregates remain labeled with observation counts.
26. **Why use PostgreSQL?** It supplies transaction guarantees, flexible analytical SQL, constraints and a supported integration path for dbt and Power BI.
27. **What is a star schema?** Facts represent events or measurements. Shared dimensions such as region, time and fuel give them consistent context.
28. **What is the fuel generation fact grain?** One reported fuel, region and UTC observation hour.
29. **How do you preserve forecast history?** The forecast fact key includes region, model, issue and target. Several issues may predict the same target.
30. **Why retain published EIA forecasts separately?** They are an external day-ahead benchmark and published issue timestamps are unavailable in the implemented feed.
31. **How do you use PostgreSQL indexes?** Primary keys enforce grain. Secondary time indexes support filters spanning several regions.
32. **What is dbt's role?** It declares the dependencies between transformation models, executes SQL inside PostgreSQL and tests the resulting relations.
33. **What is the difference between source and ref?** A source points at warehouse inputs. A ref points at another dbt model and defines a dependency.
34. **What is an example of a quality gate?** A failing duplicate grain or invalid forecast horizon returns rows and fails the dbt build.
35. **How are missing hours monitored?** Coverage compares every expected UTC hour to observations. dbt reports meaningful gaps and freshness as warnings for historical replay.
36. **How do you calculate renewable share?** Divide renewable MWh by positive classified generation MWh. Expose unclassified generation separately.
37. **Why compute shares after aggregation?** An average of daily percentages weights a small day the same as a large one. The energy-weighted fraction divides summed MWh.
38. **Can weather-load correlation establish causality?** Other factors such as holidays, seasonality and industrial demand can explain part of the association.
39. **What is the seasonal naive forecast?** Repeat each hour from the last full week.
40. **What features does gradient boosting use?** Hour cycles, weekday, weekend, month, shifted demand lags and past-only rolling averages.
41. **How are future gradient-boosting lags obtained?** Predict one hour at a time, then append the prediction for constructing later lags.
42. **What is Holt-Winters doing?** It estimates smoothed demand level, damped trend and a daily seasonal pattern in historical observations.
43. **What is time-series leakage?** It occurs when information from after the issue time influences training features or predictions.
44. **Why leave future observed weather out?** Archive observations may only be known after the target hour. Operational weather predictors would need issue-time forecast snapshots.
45. **Why use chronological splits?** Their direction mirrors production, where only earlier values are available for prediction.
46. **What does WAPE measure?** The sum of absolute prediction errors divided by the sum of absolute demand.
47. **What if demand equals zero?** WAPE remains undefined when the whole denominator is zero. MAPE excludes zero-demand targets and is undefined if all targets are zero.
48. **How are models selected?** Compare validation windows by mean WAPE with MAE used for the fallback or tie. Report the final holdout separately.
49. **How does Power BI access data?** The report imports exported CSV files or the same Gold and warehouse relations via Power Query.
50. **What makes dashboard totals trustworthy?** DAX measures use explicit MWh and MW aggregations and shared region/date filter dimensions.
51. **Why use Airflow?** It defines dependencies, retries and timeouts and shows the state of each local execution.
52. **How do you prevent scheduled and historical jobs from overlapping?** Both use the same DAG with one active run. Manual CLI writers should run while Airflow is idle.
53. **What does Docker Compose add?** It defines versioned services, project networks, dependency probes and named volumes for reproducible local setup.
54. **How do you troubleshoot a failed Spark load?** Check Java and the active backend, confirm the extraction manifest points to complete Bronze writes, and inspect the processing log.
55. **What do you do when coverage is lower than expected?** Inspect the exact gap interval and its source/quarantine records, then retry a narrow range or record the source limitation.
56. **How would you scale or improve this project?** Add forecast-time weather vintages, richer geographic proxies, compact incremental Silver partitions and separate execution infrastructure when measurements justify it.
