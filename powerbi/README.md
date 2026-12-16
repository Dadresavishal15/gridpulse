# GridPulse in Power BI Desktop

The entry point is [GridPulse.pbip](GridPulse.pbip). The enhanced PBIR report has five pages. The semantic model uses TMSL, import partitions in Power Query, a shared calendar and region dimension, and a fuel dimension. Desktop stores local connection credentials in its own data source settings.

## Refresh from CSV

1. Use the verified CSV files already present in this workspace under `data/exports`, or regenerate them with `docker compose run --rm worker export` or `python -m gridpulse.cli export` after building the Gold marts.
2. Open `GridPulse.pbip` in a recent Power BI Desktop version that supports enhanced PBIR. If prompted, enable the applicable Power BI project and enhanced report format preview options, then restart Desktop.
3. Select **Transform data** and **Manage parameters**. Set `GridSource` to `CSV` and `GridExportFolder` to the absolute path to this repository's `data\exports` directory.
4. Select **Close & Apply**, then **Refresh**. Check all five page tabs, select one region and date period, and confirm that charts change. The forecast page includes a model slicer.
5. To save a PBIX copy, choose **File > Save As** and select **Power BI file (*.pbix)**. Keep the PBIP folder for version control.

## Refresh from PostgreSQL

Set `GridSource` to `PostgreSQL`, `GridServer` to the host and port visible to Desktop, and `GridDatabase` to the warehouse database. Enter the local database credentials through the Desktop credential dialog. Complete **Close & Apply** and **Refresh**. For repeat use create a local database login with select access to the warehouse and Gold schemas.

## Automatic local DirectQuery refresh

The separate DirectQuery project reads regular PostgreSQL views in the `powerbi_live` schema. These views expose the snapshot in the `powerbi` schema to the PostgreSQL connector. The final Airflow task updates all ten reporting relations and the publication timestamp in one transaction after the other pipeline tasks succeed. A failed publication leaves the previous snapshot readable.

To bootstrap after a successful pipeline run, run `docker compose run --rm worker publish-powerbi`. Create a dedicated local login with read access to the reporting schema only. In PostgreSQL, create the role `gridpulse_powerbi` with `LOGIN`, set its password with the interactive psql command `\password gridpulse_powerbi`, and run the publication command again to grant schema usage and read access. Store that password locally.

Generate the local copy with `python powerbi/build_live_project.py artifacts/powerbi-live --server 127.0.0.1:5432 --database gridpulse`. Use the host port of your Compose stack. Open `GridPulse-Live.pbip` and enter the local reporting login in Power BI Desktop. In each page's format settings, verify that **Page refresh** is on and the interval is one minute. Automatic page refresh applies to the active page while Power BI Desktop is open. The original CSV-based PBIX remains available as an offline snapshot.

Do not publish to Power BI Service. The report files can be regenerated using `python powerbi/build_project.py`. A report refreshed from fixture exports is useful for checking layout and interaction. Use live exports for portfolio screenshots and results.

[PBIP project format](https://learn.microsoft.com/power-bi/developer/projects/projects-overview) · [Report format](https://learn.microsoft.com/power-bi/developer/projects/projects-report) · [Semantic model formats](https://learn.microsoft.com/power-bi/developer/projects/projects-dataset) · [Automatic page refresh](https://learn.microsoft.com/power-bi/create-reports/desktop-automatic-page-refresh)
