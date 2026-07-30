# DHIS2 Climate Indicator Manager

DHIS2 Climate Indicator Manager is a production-oriented Python Streamlit application that connects to any DHIS2 instance, downloads ERA5 climate variables from a selected dataset, calculates climate indicators in Pandas, creates missing metadata in DHIS2, uploads calculated values, completes the dataset, and optionally triggers analytics table refreshes.

## Core capabilities

- Authenticate against any DHIS2 instance using the DHIS2 Web API.
- Retrieve datasets, organisation units, and periods for interactive selection.
- Download raw dataset values from DHIS2 and transform them into Pandas DataFrames.
- Detect which indicators can be calculated from available variables.
- Load formulas from JSON instead of hard-coding them.
- Resolve indicator dependencies with NetworkX.
- Create missing data elements automatically and link them to the selected dataset.
- Upload only calculated indicator values using chunked, threaded dataValueSets requests.
- Complete the dataset through completeDataSetRegistrations.
- Trigger analytics refresh so uploaded values become available downstream faster.
- Export workflow outputs to Excel using OpenPyXL.
- Persist lightweight application state in SQLite and write detailed logs.

## Supported indicators

Currently implemented:

- Wet Bulb Temperature
- Temperature Humidity Index
- Heat Index
- Dew Point Depression

Future-ready formula slots are already present in the JSON catalog for indicators such as WBGT and VPD.

## Technology stack

- Python 3.12
- Streamlit
- Pandas
- NumPy
- Requests
- SQLite
- SymPy
- NetworkX
- Pydantic
- OpenPyXL
- JSON and YAML

## Project structure

```text
.
|-- config/
|-- docs/
|-- examples/
|-- src/dhis2_climate_indicator_manager/
|-- tests/
|-- pyproject.toml
|-- requirements.txt
`-- settings.json
```

## Quick start

1. Create a Python 3.12 virtual environment.
2. Install the project and its dependencies with `pip install -e .`.
3. Start the app with `python -m dhis2_climate_indicator_manager` or `streamlit run src/dhis2_climate_indicator_manager/streamlit_app.py`.
4. Log in to a DHIS2 instance.
5. Select a dataset, organisation units, and periods.
6. Run the workflow.
7. Review logs, metrics, and preview tables.
8. Export the result to Excel if required.

## Configuration

Runtime settings live in settings.json.

- `application.formula_path`: path to the indicator JSON catalog.
- `application.max_workers`: concurrent upload worker count.
- `application.chunk_size`: DHIS2 upload batch size.
- `application.trigger_analytics_after_upload`: toggle analytics refresh.
- `variable_aliases`: reusable climate variable matching rules.

## Formula design

Indicators are defined in config/indicators.json with:

- identifier and display metadata
- DHIS2 metadata hints
- SymPy-compatible expressions
- required raw inputs
- optional indicator dependencies
- enablement flags

This keeps the calculation engine generic and reusable across implementations.

## Documentation

- docs/installation_guide.md
- docs/api_documentation.md
- docs/developer_documentation.md
- docs/maintenance_guide.md
- docs/user_manual.md
