# User Manual

## Login

1. Start the Streamlit application.
2. Enter the DHIS2 base URL.
3. Enter your username and password.
4. Select `Login and Load Metadata`.

If authentication succeeds, datasets and organisation units will be loaded.

## Select context

1. Choose the source dataset.
2. Select one or more facilities assigned to that dataset. Use `Select all assigned facilities` when appropriate.
3. Select one or more periods.
4. In `Indicator Quality Assessment`, select only the indicators you want to calculate and upload.
5. Expand `View indicator formulas and required inputs` to review each mathematical formula before running.

## Run the workflow

Select `Calculate Indicators`. Choose one of these upload behaviours first:

- `Manual approval` (default): calculates and previews results locally. Use
  `Upload calculated indicators to DHIS2` only after reviewing them.
- `Upload automatically`: calculates, creates missing metadata, uploads values,
  completes the dataset, and requests the configured analytics refresh in one run.

When publishing to DHIS2, the application will:

1. Read the dataset metadata.
2. Download all dataset values for the selected scope.
3. Detect which indicators are calculable from available variables.
4. Create any missing DHIS2 data elements.
5. Link those data elements to the selected dataset.
6. Calculate indicator values.
7. Upload the calculated indicator data values.
8. Complete the dataset.
9. Trigger an analytics refresh for the latest one year of aggregate data if enabled.

The analytics refresh skips resource, event, and enrolment tables. It is still
a DHIS2-wide maintenance job, so it cannot be limited to one dataset or one
facility; `analytics_last_years` in `settings.json` controls its recent-data
window and defaults to `1`.

## ERA5-Land monthly dataset

For a dataset containing `Air temperature (ERA5-Land)`, `Min temperature
(ERA5-Land)`, `Max air temperature (ERA5-Land)`, and `Relative humidity
(ERA5-Land)`, the workflow calculates and uploads these data elements when
they do not already exist:

- `THI_max`, `THI_mean`, `THI_min`
- `Tw_max`, `Tw_mean`, `Tw_min`

The same monthly relative-humidity value is used for the maximum, mean, and
minimum temperature variants. Globe temperature and WBGT are not calculated
from this source dataset because they require radiation and wind measurements.

## Review outputs

Use the dashboard to review:

- login status
- selected dataset and periods
- downloaded record count
- number of indicators calculated
- number of indicator values uploaded
- number of created data elements
- execution time
- warnings

The page also shows raw data preview, calculated data preview, and log output.

## Export results

After a successful run, use `Download Excel Export` to download an Excel workbook containing raw data, calculated data, and a summary sheet.
