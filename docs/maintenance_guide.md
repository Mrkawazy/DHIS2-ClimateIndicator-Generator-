# Maintenance Guide

This guide explains how to maintain and extend the DHIS2 Climate Indicator Manager without needing to rediscover the project structure each time.

## What the App Does

The app connects to DHIS2, downloads climate data values from a selected dataset, pivots those values into climate variables, calculates indicators from formulas, optionally creates missing DHIS2 data elements, uploads calculated values, completes the dataset, and exports or analyses the result.

The Streamlit interface has three main areas:

- `Workflow`: login, dataset/facility/period selection, formula editing, calculation, and upload.
- `Results`: execution metrics, warnings, raw data preview, calculated data preview, logs, and Excel export.
- `Analysis`: climate trends, health/data element analysis, and climate-vs-health comparisons generated from the latest run.

## Project Map

```text
config/
  indicators.json              Default indicator formulas.
  metadata_templates.yaml      Defaults for generated DHIS2 metadata.

docs/
  maintenance_guide.md         This guide.
  developer_documentation.md   Architecture notes.
  user_manual.md               End-user workflow notes.

src/dhis2_climate_indicator_manager/
  app.py                       Dependency wiring and application context.
  streamlit_app.py             Streamlit UI, formula workbench, results, analysis.
  clients/dhis2_client.py      DHIS2 HTTP wrapper, authentication, retries.
  config/loader.py             JSON/YAML/settings loading.
  config/models.py             Typed settings models.
  domain/models.py             Shared dataclasses passed across services.
  indicators/calculator.py     Formula parsing and vectorized calculations.
  indicators/dependency_engine.py
                               Calculation order for dependent indicators.
  indicators/formula_models.py Pydantic models for formula definitions.
  indicators/formula_repository.py
                               Loads formula JSON.
  services/data_download_service.py
                               Downloads DHIS2 dataValueSets and pivots data.
  services/metadata_service.py Creates and links DHIS2 data elements.
  services/upload_service.py   Uploads calculated indicator values.
  services/completion_service.py
                               Completes datasets after upload.
  services/analytics_service.py
                               Triggers DHIS2 analytics refresh.
  services/orchestration_service.py
                               Coordinates the full workflow.
  services/export_service.py   Excel export.
  utils/pandas_utils.py        Dataframe reshaping helpers.
  utils/retry.py               Shared retry helper.

tests/
  test_*.py                    Focused service and utility tests.
```

## Runtime Configuration

Main runtime settings are in `settings.json`.

Important fields:

- `application.formula_path`: default formula catalog, normally `config/indicators.json`.
- `application.request_timeout_seconds`: default DHIS2 request timeout.
- `application.max_retries`: retry count for DHIS2 requests.
- `application.chunk_size`: data value upload chunk size.
- `dhis2.data_value_query_org_unit_chunk_size`: number of facilities per download request.
- `variable_aliases`: maps DHIS2 data element names to canonical formula variables such as `temperature_mean`, `relative_humidity`, and `rainfall`.

If a raw DHIS2 data element is not detected, update `variable_aliases` first. The downloader identifies variables by matching aliases against DHIS2 data element names.

## Data Flow

1. User logs in through the Streamlit sidebar.
2. `AuthService` authenticates through `DHIS2Client`.
3. `MetadataService` loads datasets and organisation units.
4. User selects dataset, facilities, periods, and formulas.
5. `WorkflowOrchestrator.run()` starts the workflow.
6. `DataDownloadService.download_dataset_values()` downloads `/api/dataValueSets`.
7. `data_values_to_frame()` creates raw rows with `period`, `org_unit`, `data_element_id`, `data_element_name`, and `value`.
8. `pivot_climate_data()` maps data element names to canonical variables and pivots them wide.
9. `IndicatorCalculator` calculates formulas using SymPy and NumPy.
10. If publishing, `MetadataService` ensures indicator data elements exist.
11. `UploadService` posts calculated values back to DHIS2.
12. `CompletionService` completes the dataset.
13. `AnalyticsService` optionally triggers analytics refresh.
14. The UI stores the `WorkflowResult` in Streamlit session state for results and analysis.
15. The Analysis tab uses `calculated_dataframe` for climate variables and `raw_dataframe` for health or dataset data elements.

## Formula System

Default formulas live in `config/indicators.json`. Each indicator includes:

- `id`: dataframe column and internal key.
- `name`: display name and DHIS2 metadata name.
- `short_name`: DHIS2 short name.
- `expression`: mathematical formula.
- `required_inputs`: raw climate variables needed by the formula.
- `depends_on`: calculated indicators needed first.
- `metadata.code`: DHIS2 data element code.
- `enabled`: whether the formula is active.

The app also has a formula workbench in `streamlit_app.py`. Users can:

- edit default formulas in a table
- create new formulas with click-to-insert operators/functions
- reference raw variables and already calculated indicators
- import formula catalogs from CSV/XLSX
- export formulas to CSV/XLSX

The formula parser supports Python/SymPy style expressions and common user-entered math forms:

- `^` is accepted for powers and converted internally.
- `arctan()` is accepted as an alias for `atan()`.
- Implicit multiplication such as `0.7(TW)` and `0.023101RH` is accepted.
- Pasted math operators such as multiplication, division, and minus signs are normalized.

When adding formulas, prefer stable variable IDs without spaces, for example:

```text
WBGT_out = 0.7*TW + 0.2*Tg + 0.1*Tdb
```

If `TW`, `Tg`, or `Tdb` are calculated indicators, define them as separate indicators first, then use them in `WBGT_out`.

## Analysis Tab

The analysis tab is generated from the latest `WorkflowResult`. It does not call DHIS2 again.

It has three sub-tabs:

- `Climate Trends`: uses `WorkflowResult.calculated_dataframe`, which contains raw climate variables and calculated indicators in wide format.
- `Health Data Elements`: uses `WorkflowResult.raw_dataframe`, which contains all downloaded dataset data elements in long format.
- `Climate vs Health`: pivots raw data elements wide, joins them to calculated climate values by `period` and `org_unit`, then produces scatter plots, combined time series, and correlation tables.

Current analysis outputs:

- key counts for records, facilities, periods, variables, and data elements
- climate time series by period
- health/data element time series by period
- facility comparison charts
- monthly pattern charts
- summary statistics tables
- climate-vs-health scatter plots
- climate-vs-health combined time series
- correlation matrices
- analysis dataframe previews

Key functions in `streamlit_app.py`:

- `_render_climate_analysis()`: top-level analysis tab router.
- `_render_climate_trends_analysis()`: climate variables and calculated indicators.
- `_render_health_data_analysis()`: health or dataset data element graphs.
- `_render_climate_health_comparison()`: joined climate-vs-health analysis.
- `_prepare_analysis_frame()`: prepares calculated climate/indicator data.
- `_prepare_health_analysis_frame()`: prepares raw long-form data element records.
- `_prepare_health_wide_frame()`: pivots raw data elements wide for comparison joins.

To add more graphs, edit the relevant `_render_*_analysis()` function. Keep graph inputs adaptive by deriving numeric columns from the dataframe instead of hard-coding one indicator name.

For climate-vs-health analysis, remember that the join happens on `period` and `org_unit`. If a facility or period exists only in the climate side or only in the health side, it will not appear in the matched comparison records.

## Common Maintenance Tasks

### Add a Raw Climate Variable

1. Confirm the DHIS2 data element name or code.
2. Add a canonical name and aliases in `settings.json` under `variable_aliases`.
3. Use the canonical name in formulas.
4. Run a calculation preview and check the raw/calculated previews.

### Add a Default Indicator

1. Add the indicator to `config/indicators.json`.
2. Use canonical raw variables from `settings.json`.
3. If the formula uses another indicator, add that indicator ID to `depends_on`.
4. Run `python -m compileall src tests`.
5. Run the app and verify the formula appears in the formula workbench.

### Change DHIS2 Metadata Defaults

Edit `config/metadata_templates.yaml`.

For custom metadata behavior such as groups, option sets, legends, or sharing, extend `MetadataService`.

### Troubleshoot No Data

If the app warns that no DHIS2 values were found:

- confirm the selected periods have entered data
- confirm selected facilities are assigned to the dataset
- confirm the user account can read those facilities
- check whether the dataset period type is Monthly

If values are found but no climate variables are detected:

- inspect the Raw Dataset Preview
- compare `data_element_name` values with `settings.json` aliases
- add missing aliases and rerun

### Troubleshoot Slow Completion

Dataset completion can be slow on DHIS2. The completion request has a longer timeout than normal API calls. If it still times out:

- reduce the number of facilities and periods per run
- retry after checking whether values uploaded successfully
- check DHIS2 server logs if available
- consider increasing the completion timeout in `CompletionService`

## Local Development

Install dependencies:

```powershell
pip install -e .[dev]
```

Run the app:

```powershell
python -m streamlit run src\dhis2_climate_indicator_manager\streamlit_app.py
```

Run tests:

```powershell
pytest
```

Syntax check only:

```powershell
python -m compileall src tests
```

## Testing Strategy

Useful test areas:

- `utils/pandas_utils.py`: empty data, alias matching, pivot shape.
- `indicators/calculator.py`: formula syntax, dependencies, missing inputs.
- `services/metadata_service.py`: metadata lookup, creation, dataset linking.
- `services/orchestration_service.py`: preview mode versus publish mode.

When fixing a production issue, add a focused test for the bug if the behavior can be reproduced without a live DHIS2 server.

## Safe Change Checklist

Before handing over a change:

1. Run `python -m compileall src tests`.
2. Run `pytest` when dependencies are installed.
3. Start the Streamlit app.
4. Log in to DHIS2.
5. Run a small preview with one facility and one period.
6. Check Results warnings and Logs.
7. Check all Analysis sub-tabs: Climate Trends, Health Data Elements, and Climate vs Health.
8. Only then test automatic upload on a controlled selection.
