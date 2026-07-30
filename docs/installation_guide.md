# Installation Guide

## Prerequisites

- Windows 10 or later
- Python 3.12
- Network access to a DHIS2 instance
- A DHIS2 user with permission to read datasets, create metadata, upload data values, complete datasets, and trigger analytics if that option is enabled

## Local development install

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e .
```

If an existing virtual environment reports `Unable to create process`, its
base Python installation is no longer available. Remove only that environment,
then recreate and install it:

```powershell
Remove-Item -Recurse -Force .venv
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e .
```

## Run the Streamlit application

```powershell
python -m dhis2_climate_indicator_manager
```

Or run Streamlit directly:

```powershell
streamlit run .\src\dhis2_climate_indicator_manager\streamlit_app.py
```

## Runtime files

The app creates these directories on first run if they do not exist:

- data/
- logs/
- exports/

## Configuration notes

- Update settings.json before deployment if you want different chunk sizes, retry limits, or export locations.
- Adjust config/indicators.json to add or enable more formulas.
- Adjust config/metadata_templates.yaml if your DHIS2 implementation requires different metadata defaults.

## Packaging note

The repository still contains legacy Windows packaging assets from the earlier desktop build, but they have not been reworked or validated for Streamlit distribution.
