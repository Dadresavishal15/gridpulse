# Live source coverage

The historical period spans January 1, 2024 through January 1, 2026 exclusive in UTC. Each region and dataset has 17,544 expected hours. The table reports distinct observed region-hours. Fuel coverage counts hours with at least one valid reported fuel record.

| Region | Demand | Published forecast | Net generation | Fuel generation | Weather |
| --- | ---: | ---: | ---: | ---: | ---: |
| CISO | 17,448 (99.45%) | 17,447 (99.45%) | 17,448 (99.45%) | 17,448 (99.45%) | 17,544 (100.00%) |
| ERCO | 17,496 (99.73%) | 17,496 (99.73%) | 17,496 (99.73%) | 17,496 (99.73%) | 17,544 (100.00%) |
| MISO | 17,497 (99.73%) | 17,520 (99.86%) | 17,497 (99.73%) | 17,497 (99.73%) | 17,544 (100.00%) |
| NYIS | 17,544 (100.00%) | 17,544 (100.00%) | 17,544 (100.00%) | 17,516 (99.84%) | 17,544 (100.00%) |
| PJM | 17,472 (99.59%) | 17,471 (99.58%) | 17,472 (99.59%) | 17,469 (99.57%) | 17,544 (100.00%) |

The actual historical electricity observations came from official EIA-930 six-month balance CSVs. The original MW fields describe time-weighted averages for an hour. The project stores the equivalent MWh for that one-hour interval. It uses the original reported fields and leaves hours without valid source values as gaps. Blank individual fuel fields are omitted. Changes in EIA storage subtypes affect comparisons across the June 2024 boundary, when the export changes from combined hydro and pumped storage to separate fields.

Open-Meteo ERA5 provided 87,720 historical weather observations in 265 completed batches, with no quarantined weather rows. A separate incremental run reread the three-day lookback and collected 120 new observations for January 1, 2026 across the five regions. Weather proxies are Sacramento, Austin, Indianapolis, Albany and Philadelphia respectively.

Validation quarantined 263 demand values, 263 net generation values and 242 published forecast values from the balance CSVs. The fuel series had 693,555 accepted component records. Coverage for fuel uses the region-hour grain rather than the component count.

To recalculate, run `python -m gridpulse.cli coverage` after warehouse loading or `python -m gridpulse.cli coverage --layer bronze` directly against live source batches. The [warehouse coverage JSON](results/coverage.json) lists every missing UTC range. API-based EIA extraction still requires a key.

[EIA-930 definitions and bulk downloads](https://www.eia.gov/electricity/930-content/about.html) · [Open-Meteo historical weather](https://open-meteo.com/en/docs/historical-weather-api)
