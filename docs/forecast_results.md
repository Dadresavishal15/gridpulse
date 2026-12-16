# Forecast results on published EIA demand

Models were evaluated on the 168 UTC hours from December 25, 2025 at 00:00 through December 31 at 23:00. Demand came from the official EIA-930 balance files. Each region also had three earlier seven-day validation windows. The model chosen for each region used mean validation WAPE, with MAE as a fallback and tie-breaker.

## Holdout WAPE

| Region | Weekly seasonal naive | Gradient boosting | Holt-Winters | EIA published day-ahead benchmark | Selected on validation |
| --- | ---: | ---: | ---: | ---: | --- |
| CISO | 6.245% | 5.704% | 4.807% | 6.376% | Gradient boosting |
| ERCO | 7.504% | 9.280% | 8.376% | 1.940% | Gradient boosting |
| MISO | 13.757% | 7.425% | 15.643% | 3.015% | Holt-Winters |
| NYIS | 6.599% | 10.371% | 9.594% | 4.091% | Holt-Winters |
| PJM | 11.287% | 8.339% | 13.838% | 3.223% | Holt-Winters |

## Holdout absolute errors for the selected model

| Region | Model | MAE (MWh) | RMSE (MWh) |
| --- | --- | ---: | ---: |
| CISO | Gradient boosting | 1,329.5 | 1,615.7 |
| ERCO | Gradient boosting | 4,701.7 | 5,704.7 |
| MISO | Holt-Winters | 11,205.6 | 14,023.7 |
| NYIS | Holt-Winters | 1,792.9 | 1,962.5 |
| PJM | Holt-Winters | 13,571.1 | 16,494.8 |

Validation choices were preserved when recording the later test scores. EIA's published targets were scored separately. They have a day-ahead horizon, while the three project models predict the full seven days from one issue time. Future forecasts in the exports start after the last stored historical demand hour in 2025.

The [full result JSON](results/forecast.json) contains all models, windows, MAE, RMSE, WAPE and MAPE. The [EIA asset manifest](results/import-eia.json) records the downloaded filenames and SHA-256 digests.

[EIA-930 definitions and time reporting](https://www.eia.gov/electricity/930-content/about.html)
