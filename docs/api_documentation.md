# API Documentation

## Application entry point

### `dhis2_climate_indicator_manager.app.main()`

Builds the shared service context used by the Streamlit application.

### `dhis2_climate_indicator_manager.streamlit_app.render()`

Renders the Streamlit interface, manages session state, authenticates users, and runs the orchestration workflow.

## Client layer

### `DHIS2Client`

Primary HTTP wrapper over the DHIS2 Web API.

- `authenticate(credentials)`
- `get(path, params=None)`
- `post(path, payload, params=None)`
- `put(path, payload)`
- `delete(path, params=None)`

## Service layer

### `AuthService`

- `login(credentials)`

### `MetadataService`

- `get_datasets()`
- `get_organisation_units()`
- `get_periods(period_type)` — generates the most recent 60 standard Monthly
  ISO periods locally; it does not use the optional `/api/periods` endpoint.
- `get_dataset_data_elements(dataset_id)`
- `get_default_option_combo_ids()`
- `ensure_indicator_data_elements(dataset_id, indicators, existing_data_elements)`

### `DataDownloadService`

- `download_dataset_values(selection, data_elements)`

Returns raw long-form data, a wide pivoted climate DataFrame, and canonical variable mapping.

### `UploadService`

- `upload_data_values(upload_frame, category_option_combo_id, attribute_option_combo_id, progress_callback=None)`

Uploads calculated indicators only. Uploads use chunking and a thread pool. If an exception occurs after partial success, the service attempts rollback by deleting previously uploaded values.

### `CompletionService`

- `complete_dataset(selection, attribute_option_combo_id)`

### `AnalyticsService`

- `trigger()`

### `ExportService`

- `export_run(export_path, result)`

### `WorkflowOrchestrator`

- `run(selection, progress=None)`

Coordinates the full middleware workflow from metadata inspection to upload completion.

## Indicator engine

### `FormulaRepository`

- `load(path)`

### `DependencyEngine`

- `resolve_order(indicators)`

### `IndicatorCalculator`

- `determine_calculable_indicators(dataframe, indicators)`
- `calculate(dataframe, indicators, indicator_id_to_data_element_id=None)`

The calculator parses expressions with SymPy, vectorizes them with NumPy, and appends the resulting indicator columns to the working DataFrame.
