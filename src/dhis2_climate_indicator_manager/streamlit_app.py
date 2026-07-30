"""Streamlit interface for the DHIS2 Climate Indicator Manager."""

from __future__ import annotations

import logging
import re
import sys
from io import BytesIO
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st
from pydantic import ValidationError

# ``streamlit run path/to/streamlit_app.py`` adds the directory containing this
# file to ``sys.path``, not the repository's ``src`` directory.  Make direct
# script launches work with this project's src-layout package as well as the
# installed console entry point.
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dhis2_climate_indicator_manager.app import ApplicationContext, build_application_context
from dhis2_climate_indicator_manager.domain.models import (
    DatasetSummary,
    LoginCredentials,
    OrganisationUnit,
    PeriodSummary,
    SelectionContext,
    WorkflowResult,
)
from dhis2_climate_indicator_manager.indicators.formula_models import IndicatorDefinition, IndicatorMetadata
from dhis2_climate_indicator_manager.indicators.calculator import (
    parse_formula,
)


class StreamlitLogHandler(logging.Handler):
    def __init__(self, buffer: list[str]) -> None:
        super().__init__()
        self.buffer = buffer

    def emit(self, record: logging.LogRecord) -> None:
        self.buffer.append(self.format(record))


def render() -> None:
    st.set_page_config(
        page_title="DHIS2 Climate Indicator Manager",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    _apply_theme()
    _initialize_state()

    context = build_application_context()
    cached_connection = context.settings_repository.load("connection")

    st.title("DHIS2 Climate Indicator Manager")
    st.caption(
        "Connect to DHIS2, download ERA5 variables, calculate climate indicators, create missing metadata, upload indicator values, and complete datasets."
    )

    credentials = _render_connection_panel(cached_connection)
    _render_status_banner()

    if st.session_state.get("connected"):
        workflow_tab, results_tab, analysis_tab = st.tabs(["Workflow", "Results", "Analysis"])
        with workflow_tab:
            _render_selection_and_run(context, credentials)
        with results_tab:
            _render_results(context, credentials)
        with analysis_tab:
            _render_climate_analysis()
    else:
        st.info("Authenticate to a DHIS2 instance to load datasets, organisation units, and periods.")


def _initialize_state() -> None:
    defaults = {
        "connected": False,
        "connection_status": "Disconnected",
        "datasets": {},
        "organisation_units": {},
        "period_cache": {},
        "selected_dataset_id": None,
        "latest_result": None,
        "log_messages": [],
        "last_progress": {"phase": "idle", "message": "Idle", "percent": 0},
        "auth_error": None,
        "credentials": {},
        "pending_upload_selection": None,
        "custom_indicators": [],
        "edited_indicator_catalog": None,
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


def _apply_theme() -> None:
    st.markdown(
        """
        <style>
        .stApp {
            background:
                radial-gradient(circle at top left, rgba(19, 101, 140, 0.16), transparent 30%),
                radial-gradient(circle at top right, rgba(234, 124, 43, 0.18), transparent 28%),
                linear-gradient(180deg, #f7fbfd 0%, #eef5f8 100%);
        }
        .status-card {
            border: 1px solid rgba(31, 95, 139, 0.16);
            background: rgba(255, 255, 255, 0.92);
            border-radius: 16px;
            padding: 1rem 1.2rem;
            margin-bottom: 1rem;
            box-shadow: 0 10px 30px rgba(31, 95, 139, 0.08);
        }
        .metric-panel {
            border: 1px solid rgba(197, 210, 221, 0.85);
            background: rgba(255, 255, 255, 0.9);
            border-radius: 14px;
            padding: 0.9rem 1rem;
        }
        .stMultiSelect [data-baseweb="tag"] {
            background-color: rgba(31, 95, 139, 0.12);
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _render_connection_panel(cached_connection: dict[str, str]) -> LoginCredentials:
    with st.sidebar:
        st.header("Connection")
        default_url = st.session_state["credentials"].get("base_url", cached_connection.get("base_url", ""))
        default_username = st.session_state["credentials"].get("username", cached_connection.get("username", ""))
        url = st.text_input("DHIS2 URL", value=default_url, placeholder="https://your-dhis2-instance")
        username = st.text_input("Username", value=default_username)
        password = st.text_input("Password", type="password")
        credentials = LoginCredentials(base_url=url.strip(), username=username.strip(), password=password)

        if st.button("Login and Load Metadata", type="primary", use_container_width=True):
            _handle_login(credentials)

        if st.session_state.get("auth_error"):
            st.error(st.session_state["auth_error"])

        st.divider()
        st.caption(f"Status: {st.session_state['connection_status']}")
    return credentials


def _handle_login(credentials: LoginCredentials) -> None:
    if not credentials.base_url or not credentials.username or not credentials.password:
        st.session_state["auth_error"] = "DHIS2 URL, username, and password are required."
        st.session_state["connected"] = False
        return

    context = build_application_context()
    log_handler = _attach_log_handler(context)
    try:
        profile = context.auth_service.login(credentials)
        datasets = context.metadata_service.get_datasets()
        organisation_units = context.metadata_service.get_organisation_units()
        st.session_state["datasets"] = {item.id: asdict(item) for item in datasets}
        st.session_state["organisation_units"] = {item.id: asdict(item) for item in organisation_units}
        st.session_state["period_cache"] = {}
        st.session_state["connected"] = True
        st.session_state["connection_status"] = f"Connected as {profile.get('username', credentials.username)}"
        st.session_state["auth_error"] = None
        st.session_state["credentials"] = {
            "base_url": credentials.base_url,
            "username": credentials.username,
            "password": credentials.password,
        }
        context.settings_repository.save(
            "connection",
            {"base_url": credentials.base_url, "username": credentials.username},
        )
    except Exception as exc:
        st.session_state["auth_error"] = str(exc)
        st.session_state["connected"] = False
        st.session_state["connection_status"] = "Disconnected"
    finally:
        context.logger.removeHandler(log_handler)


def _render_status_banner() -> None:
    status = st.session_state["connection_status"]
    progress = st.session_state["last_progress"]
    st.markdown(
        f"""
        <div class="status-card">
            <strong>{status}</strong><br/>
            Phase: {progress['phase']}<br/>
            Message: {progress['message']}
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_selection_and_run(context: ApplicationContext, credentials: LoginCredentials) -> None:
    datasets = {
        key: DatasetSummary(**value)
        for key, value in st.session_state["datasets"].items()
    }
    organisation_units = {
        key: OrganisationUnit(**value)
        for key, value in st.session_state["organisation_units"].items()
    }

    st.subheader("Selection")
    left, middle, right = st.columns([1.2, 1, 1])
    dataset_id = left.selectbox(
        "Dataset",
        options=list(datasets.keys()),
        format_func=lambda item: datasets[item].display_name,
        index=_resolve_dataset_index(datasets),
    )
    st.session_state["selected_dataset_id"] = dataset_id

    selected_dataset = datasets[dataset_id]
    period_map = _get_periods_for_dataset(context, credentials, selected_dataset)

    assigned_organisation_units = {
        org_unit_id: organisation_units[org_unit_id]
        for org_unit_id in selected_dataset.organisation_unit_ids
        if org_unit_id in organisation_units
    }
    assigned_org_unit_ids = list(assigned_organisation_units)
    org_unit_widget_key = f"organisation_units_{dataset_id}"
    if middle.button(
        "Select all assigned facilities",
        key=f"select_all_organisation_units_{dataset_id}",
        disabled=not assigned_org_unit_ids,
        use_container_width=True,
    ):
        st.session_state[org_unit_widget_key] = assigned_org_unit_ids
    org_unit_ids = middle.multiselect(
        "Assigned facilities",
        options=assigned_org_unit_ids,
        format_func=lambda item: assigned_organisation_units[item].name,
        key=org_unit_widget_key,
        placeholder="Select facilities assigned to this dataset",
    )
    if not assigned_org_unit_ids:
        middle.warning("No facilities are assigned to this dataset for your DHIS2 account.")
    period_ids = right.multiselect(
        "Periods",
        options=list(period_map.keys()),
        format_func=lambda item: f"{item} - {period_map[item].name}",
    )

    configured_indicators = _get_editable_catalog(context)
    _render_formula_workbench(context, configured_indicators)
    all_indicators = _get_editable_catalog(context)
    indicator_by_id = {indicator.id: indicator for indicator in all_indicators}
    indicator_widget_key = f"indicators_{dataset_id}"
    if indicator_widget_key not in st.session_state:
        st.session_state[indicator_widget_key] = list(indicator_by_id)
    else:
        st.session_state[indicator_widget_key] = [
            indicator_id
            for indicator_id in st.session_state[indicator_widget_key]
            if indicator_id in indicator_by_id
        ]

    st.subheader("Indicator Quality Assessment")
    selected_indicator_ids = st.multiselect(
        "Indicators to calculate and upload",
        options=list(indicator_by_id),
        format_func=lambda indicator_id: indicator_by_id[indicator_id].name,
        key=indicator_widget_key,
        help="Unselect an indicator to exclude it from calculation, DHIS2 data-element creation, and upload.",
    )
    with st.expander("View indicator formulas and required inputs", expanded=False):
        variable_aliases = context.settings.variable_aliases
        for indicator in all_indicators:
            st.markdown(f"**{indicator.name}** (`{indicator.metadata.code}`)")
            st.caption(indicator.description)
            st.code(indicator.expression, language=None)
            required_inputs = ", ".join(
                _format_required_input(input_name, variable_aliases) for input_name in indicator.required_inputs
            )
            st.caption(f"Data elements used: {required_inputs or 'None'}")

    upload_mode = st.radio(
        "DHIS2 upload behavior",
        options=["Manual approval", "Upload automatically"],
        index=0,
        horizontal=True,
        help="Manual approval calculates a preview only. Automatic upload creates missing data elements, uploads values, completes the dataset, and requests analytics.",
    )

    progress_placeholder = st.empty()
    progress_bar = st.progress(st.session_state["last_progress"]["percent"])

    if st.button("Calculate Indicators", type="primary"):
        if not org_unit_ids or not period_ids or not selected_indicator_ids:
            st.error("Select at least one assigned facility, period, and indicator.")
        else:
            selection = SelectionContext(
                dataset=selected_dataset,
                organisation_units=[assigned_organisation_units[item_id] for item_id in org_unit_ids],
                periods=[period_map[item_id] for item_id in period_ids],
                indicator_ids=selected_indicator_ids,
                custom_indicators=all_indicators,
            )
            _run_workflow(
                context,
                credentials,
                selection,
                progress_placeholder,
                progress_bar,
                publish=upload_mode == "Upload automatically",
            )


def _get_editable_catalog(context: ApplicationContext) -> list[IndicatorDefinition]:
    if st.session_state["edited_indicator_catalog"] is None:
        defaults = context.formula_repository.load(context.settings.formula_path)
        st.session_state["edited_indicator_catalog"] = [_indicator_to_row(indicator) for indicator in defaults]
    return _rows_to_indicators(st.session_state["edited_indicator_catalog"], context.settings.variable_aliases)


def _render_formula_workbench(context: ApplicationContext, indicators: list[IndicatorDefinition]) -> None:
    available_variables = sorted(context.settings.variable_aliases)
    indicator_ids = sorted(indicator.id for indicator in indicators)
    symbol_options = [*available_variables, *indicator_ids]

    st.subheader("Formula Workbench")
    with st.expander("Create, edit, import, or export indicator formulas", expanded=False):
        _render_formula_import_export(context)

        st.markdown("#### Click to build formula")
        name = st.text_input("Indicator name", key="formula_name", placeholder="WBGT_out")
        code = st.text_input("DHIS2 data element code", key="formula_code", placeholder="CLIM_WBGT_OUT")
        formula_key = "formula_expression"
        st.session_state.setdefault(formula_key, "")

        symbol_col, operator_col, function_col = st.columns([1.2, 1, 1.4])
        with symbol_col:
            st.caption("Data elements and indicators")
            selected_symbol = st.selectbox(
                "Insert item",
                options=symbol_options,
                format_func=lambda item: _format_formula_symbol(item, context.settings.variable_aliases, indicators),
            )
            if st.button("Insert selected item", use_container_width=True):
                _append_to_formula(formula_key, selected_symbol)
        with operator_col:
            st.caption("Operators")
            for row in [["+", "-", "*", "/"], ["**", "^", "(", ")"]]:
                cols = st.columns(len(row))
                for index, token in enumerate(row):
                    if cols[index].button(token, key=f"operator_{token}", use_container_width=True):
                        _append_to_formula(formula_key, token)
        with function_col:
            st.caption("Advanced functions")
            for row in [["sqrt()", "atan()", "arctan()"], ["log()", "exp()", "sin()", "cos()"]]:
                cols = st.columns(len(row))
                for index, token in enumerate(row):
                    if cols[index].button(token, key=f"function_{token}", use_container_width=True):
                        _append_to_formula(formula_key, token[:-1])

        expression = st.text_area(
            "Formula",
            key=formula_key,
            placeholder="0.7*TW + 0.2*Tg + 0.1*Tdb",
            height=90,
        )
        if expression:
            inputs, dependencies, error = _infer_formula_references(
                expression,
                available_variables,
                indicator_ids,
            )
            if error:
                st.error(error)
            else:
                st.caption(f"Raw data elements: {', '.join(inputs) or 'none'}")
                st.caption(f"Calculated indicators used: {', '.join(dependencies) or 'none'}")

        if st.button("Add or update formula", type="primary", use_container_width=True):
            indicator, error = _build_indicator_from_form(
                name,
                code,
                expression,
                available_variables,
                indicator_ids,
            )
            if error:
                st.error(error)
            else:
                assert indicator is not None
                _upsert_indicator_row(indicator)
                st.success(f"Saved {indicator.name}.")
                st.rerun()

        st.markdown("#### Editable formula catalog")
        edited = st.data_editor(
            pd.DataFrame(st.session_state["edited_indicator_catalog"]),
            key="formula_catalog_editor",
            num_rows="dynamic",
            use_container_width=True,
            column_config={
                "enabled": st.column_config.CheckboxColumn("Enabled"),
                "expression": st.column_config.TextColumn("Formula", width="large"),
                "required_inputs": st.column_config.TextColumn("Raw data elements"),
                "depends_on": st.column_config.TextColumn("Calculated indicators used"),
            },
        )
        if st.button("Apply edited formula table", use_container_width=True):
            rows = edited.fillna("").to_dict("records")
            indicators_from_rows = _rows_to_indicators(rows, context.settings.variable_aliases)
            st.session_state["edited_indicator_catalog"] = [
                _indicator_to_row(indicator) for indicator in indicators_from_rows
            ]
            st.success("Formula table applied.")
            st.rerun()


def _render_formula_import_export(context: ApplicationContext) -> None:
    rows = st.session_state["edited_indicator_catalog"] or []
    csv_bytes = pd.DataFrame(rows).to_csv(index=False).encode("utf-8")
    excel_buffer = BytesIO()
    pd.DataFrame(rows).to_excel(excel_buffer, index=False)
    import_col, csv_col, excel_col = st.columns([1.4, 1, 1])
    uploaded = import_col.file_uploader("Load formulas from CSV or Excel", type=["csv", "xlsx"])
    if uploaded is not None:
        imported = _read_formula_upload(uploaded)
        if imported is not None:
            st.session_state["edited_indicator_catalog"] = imported
            st.success(f"Loaded {len(imported)} formulas.")
            st.rerun()
    csv_col.download_button("Download CSV", csv_bytes, "indicator_formulas.csv", "text/csv", use_container_width=True)
    excel_col.download_button(
        "Download Excel",
        excel_buffer.getvalue(),
        "indicator_formulas.xlsx",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True,
    )
    if st.button("Reset to default formulas", use_container_width=True):
        defaults = context.formula_repository.load(context.settings.formula_path)
        st.session_state["edited_indicator_catalog"] = [_indicator_to_row(indicator) for indicator in defaults]
        st.rerun()


def _build_indicator_from_form(
    name: str,
    code: str,
    expression: str,
    available_variables: list[str],
    indicator_ids: list[str],
) -> tuple[IndicatorDefinition | None, str | None]:
    cleaned_name = name.strip()
    cleaned_code = code.strip().upper()
    cleaned_expression = expression.strip()
    if not cleaned_name or not cleaned_code or not cleaned_expression:
        return None, "Indicator name, DHIS2 code, and formula are required."
    required_inputs, dependencies, error = _infer_formula_references(
        cleaned_expression,
        available_variables,
        indicator_ids,
        current_indicator_id=_slugify(cleaned_name),
    )
    if error:
        return None, error
    if not required_inputs and not dependencies:
        return None, "Use at least one data element or calculated indicator in the formula."
    indicator_id = _slugify(cleaned_name)
    return (
        IndicatorDefinition(
            id=indicator_id,
            name=cleaned_name,
            short_name=cleaned_name[:50],
            description=f"User-defined formula using {', '.join([*required_inputs, *dependencies])}.",
            expression=cleaned_expression,
            required_inputs=required_inputs,
            depends_on=dependencies,
            metadata=IndicatorMetadata(
                code=cleaned_code,
                description=f"User-defined formula: {cleaned_expression}",
            ),
        ),
        None,
    )


def _infer_formula_references(
    expression: str,
    available_variables: list[str],
    indicator_ids: list[str],
    current_indicator_id: str | None = None,
) -> tuple[list[str], list[str], str | None]:
    allowed = set(available_variables) | set(indicator_ids)
    try:
        parsed = parse_formula(expression, allowed)
    except Exception as exc:
        return [], [], f"Formula is not valid: {exc}"
    symbols = sorted(str(symbol) for symbol in parsed.free_symbols)
    unknown = [symbol for symbol in symbols if symbol not in allowed]
    if unknown:
        return [], [], f"Formula uses unknown data elements or indicators: {', '.join(unknown)}"
    required_inputs = [symbol for symbol in symbols if symbol in available_variables]
    dependencies = [
        symbol
        for symbol in symbols
        if symbol in indicator_ids and symbol != current_indicator_id
    ]
    return required_inputs, dependencies, None


def _indicator_to_row(indicator: IndicatorDefinition) -> dict[str, object]:
    return {
        "id": indicator.id,
        "name": indicator.name,
        "short_name": indicator.short_name,
        "code": indicator.metadata.code,
        "description": indicator.description,
        "metadata_description": indicator.metadata.description,
        "expression": indicator.expression,
        "required_inputs": ", ".join(indicator.required_inputs),
        "depends_on": ", ".join(indicator.depends_on),
        "enabled": indicator.enabled,
        "value_type": indicator.value_type,
        "aggregation_type": indicator.aggregation_type,
        "domain_type": indicator.domain_type,
    }


def _rows_to_indicators(rows: list[dict[str, object]], variable_aliases: dict[str, list[str]]) -> list[IndicatorDefinition]:
    indicators: list[IndicatorDefinition] = []
    known_ids = {str(row.get("id") or _slugify(str(row.get("name", "")))) for row in rows}
    available_variables = sorted(variable_aliases)
    for row in rows:
        name = str(row.get("name", "")).strip()
        expression = str(row.get("expression", "")).strip()
        if not name or not expression:
            continue
        indicator_id = str(row.get("id") or _slugify(name)).strip() or _slugify(name)
        required_inputs, dependencies, error = _infer_formula_references(
            expression,
            available_variables,
            sorted(known_ids),
            current_indicator_id=indicator_id,
        )
        if error:
            required_inputs = _split_cell(row.get("required_inputs"))
            dependencies = _split_cell(row.get("depends_on"))
        try:
            indicators.append(
                IndicatorDefinition(
                    id=indicator_id,
                    name=name,
                    short_name=str(row.get("short_name") or name[:50]),
                    description=str(row.get("description") or f"Formula: {expression}"),
                    value_type=str(row.get("value_type") or "NUMBER"),
                    aggregation_type=str(row.get("aggregation_type") or "AVERAGE"),
                    domain_type=str(row.get("domain_type") or "AGGREGATE"),
                    expression=expression,
                    required_inputs=required_inputs,
                    depends_on=dependencies,
                    enabled=_as_bool(row.get("enabled", True)),
                    metadata=IndicatorMetadata(
                        code=str(row.get("code") or indicator_id.upper()),
                        description=str(row.get("metadata_description") or f"Formula: {expression}"),
                    ),
                )
            )
        except ValidationError:
            continue
    return indicators


def _read_formula_upload(uploaded_file) -> list[dict[str, object]] | None:
    try:
        if uploaded_file.name.lower().endswith(".csv"):
            dataframe = pd.read_csv(uploaded_file)
        else:
            dataframe = pd.read_excel(uploaded_file)
    except Exception as exc:
        st.error(f"Could not read formula file: {exc}")
        return None
    required_columns = {"name", "expression"}
    missing = required_columns - set(dataframe.columns)
    if missing:
        st.error(f"Formula file is missing required columns: {', '.join(sorted(missing))}")
        return None
    rows = dataframe.fillna("").to_dict("records")
    return rows


def _upsert_indicator_row(indicator: IndicatorDefinition) -> None:
    rows = [
        row for row in st.session_state["edited_indicator_catalog"] if str(row.get("id")) != indicator.id
    ]
    rows.append(_indicator_to_row(indicator))
    st.session_state["edited_indicator_catalog"] = rows


def _append_to_formula(key: str, token: str) -> None:
    current = st.session_state.get(key, "").rstrip()
    spacer = "" if not current or current.endswith(("(", " ", "*", "/", "+", "-", "^")) else " "
    st.session_state[key] = f"{current}{spacer}{token}"


def _format_required_input(input_name: str, variable_aliases: dict[str, list[str]]) -> str:
    aliases = variable_aliases.get(input_name, [])
    if not aliases:
        return input_name
    return f"{input_name} ({aliases[0]})"


def _format_formula_symbol(
    symbol: str,
    variable_aliases: dict[str, list[str]],
    indicators: list[IndicatorDefinition],
) -> str:
    if symbol in variable_aliases:
        return _format_required_input(symbol, variable_aliases)
    indicator_names = {indicator.id: indicator.name for indicator in indicators}
    return f"{symbol} ({indicator_names.get(symbol, 'calculated indicator')})"


def _split_cell(value: object) -> list[str]:
    if value is None:
        return []
    return [item.strip() for item in str(value).split(",") if item.strip()]


def _as_bool(value: object) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() not in {"false", "0", "no", "off", ""}


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")
    return slug or "custom_indicator"


def _resolve_dataset_index(datasets: dict[str, DatasetSummary]) -> int:
    if not datasets:
        return 0
    selected_dataset_id = st.session_state.get("selected_dataset_id")
    dataset_ids = list(datasets.keys())
    if selected_dataset_id in dataset_ids:
        return dataset_ids.index(selected_dataset_id)
    return 0


def _get_periods_for_dataset(
    context: ApplicationContext,
    credentials: LoginCredentials,
    dataset: DatasetSummary,
) -> dict[str, PeriodSummary]:
    period_cache = st.session_state["period_cache"]
    if dataset.id in period_cache:
        return {key: PeriodSummary(**value) for key, value in period_cache[dataset.id].items()}

    if not credentials.password:
        st.warning("Re-enter your password to load periods for the selected dataset.")
        return {}

    log_handler = _attach_log_handler(context)
    try:
        context.auth_service.login(credentials)
        periods = context.metadata_service.get_periods(dataset.period_type)
        serialized = {item.id: asdict(item) for item in periods}
        st.session_state["period_cache"][dataset.id] = serialized
        return {key: PeriodSummary(**value) for key, value in serialized.items()}
    finally:
        context.logger.removeHandler(log_handler)


def _run_workflow(
    context: ApplicationContext,
    credentials: LoginCredentials,
    selection: SelectionContext,
    progress_placeholder,
    progress_bar,
    publish: bool,
) -> None:
    if not credentials.password:
        st.error("Re-enter your password before running the workflow.")
        return

    st.session_state["log_messages"] = []
    log_handler = _attach_log_handler(context)
    try:
        context.auth_service.login(credentials)

        def progress_callback(message: str, percent: int, phase: str) -> None:
            st.session_state["last_progress"] = {
                "message": message,
                "percent": percent,
                "phase": phase,
            }
            progress_placeholder.info(f"{phase}: {message}")
            progress_bar.progress(percent)

        result = context.workflow_orchestrator.run(selection, progress=progress_callback, publish=publish)
        st.session_state["latest_result"] = result
        if publish:
            st.session_state["pending_upload_selection"] = None
            st.success("Workflow completed successfully: values were uploaded and the dataset was completed.")
        else:
            st.session_state["pending_upload_selection"] = selection
            st.success("Calculation preview is ready. Review the results, then use the upload button to publish to DHIS2.")
    except Exception as exc:
        st.session_state["last_progress"] = {
            "message": str(exc),
            "percent": 0,
            "phase": "failed",
        }
        progress_placeholder.error(str(exc))
    finally:
        context.logger.removeHandler(log_handler)


def _render_results(context: ApplicationContext, credentials: LoginCredentials) -> None:
    result = st.session_state.get("latest_result")
    if result is None or not isinstance(result, WorkflowResult):
        st.info("Run a calculation first to view workflow results.")
        return

    st.subheader("Execution Dashboard")
    metrics = st.columns(8)
    metrics[0].metric("Dataset", result.stats.dataset_name)
    metrics[1].metric("Periods", len(result.stats.periods))
    metrics[2].metric("Downloaded Records", result.stats.downloaded_records)
    metrics[3].metric("Indicators Calculated", len(result.stats.indicators_calculated))
    metrics[4].metric("Indicators Uploaded", result.stats.indicators_uploaded)
    metrics[5].metric("Data Elements Created", len(result.stats.created_data_elements))
    metrics[6].metric("Warnings", len(result.stats.warnings))
    metrics[7].metric("Execution Time", f"{result.stats.execution_seconds:.2f}s")

    if result.stats.warnings:
        with st.expander("Warnings", expanded=False):
            for warning in result.stats.warnings:
                st.warning(warning)

    pending_selection = st.session_state.get("pending_upload_selection")
    if pending_selection is not None:
        st.warning("This is a calculation preview. No data elements, values, dataset completion, or analytics refresh have been sent to DHIS2.")
        if st.button("Upload calculated indicators to DHIS2", type="primary"):
            progress_placeholder = st.empty()
            progress_bar = st.progress(0)
            _run_workflow(
                context,
                credentials,
                pending_selection,
                progress_placeholder,
                progress_bar,
                publish=True,
            )

    workbook_bytes = context.export_service.export_run_bytes(result)
    st.download_button(
        label="Download Excel Export",
        data=workbook_bytes,
        file_name=f"dhis2_climate_run_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )

    raw_col, calculated_col = st.columns(2)
    with raw_col:
        st.markdown("#### Raw Dataset Preview")
        st.dataframe(result.raw_dataframe.head(500), use_container_width=True)
    with calculated_col:
        st.markdown("#### Calculated Indicator Preview")
        st.dataframe(result.calculated_dataframe.head(500), use_container_width=True)

    st.markdown("#### Logs")
    log_text = "\n".join(st.session_state.get("log_messages", [])[-300:])
    st.code(log_text or "No logs captured during this session.")


def _render_climate_analysis() -> None:
    result = st.session_state.get("latest_result")
    if result is None or not isinstance(result, WorkflowResult):
        st.info("Run a calculation first to generate analysis graphs.")
        return

    climate_tab, health_tab, comparison_tab = st.tabs(
        ["Climate Trends", "Health Data Elements", "Climate vs Health"]
    )
    with climate_tab:
        _render_climate_trends_analysis(result)
    with health_tab:
        _render_health_data_analysis(result)
    with comparison_tab:
        _render_climate_health_comparison(result)


def _render_climate_trends_analysis(result: WorkflowResult) -> None:
    dataframe = _prepare_analysis_frame(result.calculated_dataframe)
    if dataframe.empty:
        st.warning("No calculated climate records are available for analysis.")
        return

    numeric_columns = [
        column
        for column in dataframe.select_dtypes(include="number").columns
        if column not in {"period_year", "period_month"}
    ]
    if not numeric_columns:
        st.warning("The calculated dataset does not contain numeric climate variables or indicators.")
        return

    st.subheader("Climate Trends")
    filter_col, variable_col, compare_col = st.columns([1.2, 1.2, 1])
    org_units = sorted(dataframe["org_unit"].dropna().astype(str).unique())
    selected_org_units = filter_col.multiselect(
        "Facilities",
        options=org_units,
        default=org_units[: min(len(org_units), 5)],
    )
    selected_variables = variable_col.multiselect(
        "Climate variables and indicators",
        options=numeric_columns,
        default=numeric_columns[: min(len(numeric_columns), 4)],
    )
    aggregation = compare_col.selectbox("Aggregation", options=["Mean", "Maximum", "Minimum", "Median"])

    filtered = dataframe.copy()
    if selected_org_units:
        filtered = filtered[filtered["org_unit"].astype(str).isin(selected_org_units)]
    if filtered.empty or not selected_variables:
        st.warning("Select at least one facility and one numeric variable.")
        return

    aggregation_name = {
        "Mean": "mean",
        "Maximum": "max",
        "Minimum": "min",
        "Median": "median",
    }[aggregation]
    summary = filtered[selected_variables].agg(["count", "mean", "min", "max"]).transpose().reset_index()
    summary = summary.rename(columns={"index": "variable"})
    metric_cols = st.columns(4)
    metric_cols[0].metric("Records", len(filtered))
    metric_cols[1].metric("Facilities", filtered["org_unit"].nunique())
    metric_cols[2].metric("Periods", filtered["period"].nunique())
    metric_cols[3].metric("Variables", len(selected_variables))

    st.markdown("#### Time Series")
    time_series = (
        filtered.groupby("period_date", as_index=False)[selected_variables]
        .agg(aggregation_name)
        .sort_values("period_date")
    )
    st.line_chart(time_series.set_index("period_date"), use_container_width=True)

    st.markdown("#### Facility Comparison")
    facility_summary = (
        filtered.groupby("org_unit", as_index=True)[selected_variables]
        .agg(aggregation_name)
        .sort_index()
    )
    st.bar_chart(facility_summary, use_container_width=True)

    trend_col, distribution_col = st.columns(2)
    with trend_col:
        st.markdown("#### Monthly Pattern")
        monthly_pattern = (
            filtered.groupby("period_month", as_index=True)[selected_variables]
            .mean()
            .sort_index()
        )
        st.line_chart(monthly_pattern, use_container_width=True)
    with distribution_col:
        st.markdown("#### Distribution Summary")
        st.dataframe(summary, use_container_width=True, hide_index=True)

    if len(selected_variables) >= 2:
        st.markdown("#### Correlation Matrix")
        correlation = filtered[selected_variables].corr(numeric_only=True).round(3)
        st.dataframe(correlation, use_container_width=True)

    st.markdown("#### Analysis Dataset")
    st.dataframe(
        filtered[["period", "org_unit", *selected_variables]].sort_values(["period", "org_unit"]).head(1000),
        use_container_width=True,
    )


def _render_health_data_analysis(result: WorkflowResult) -> None:
    dataframe = _prepare_health_analysis_frame(result.raw_dataframe)
    if dataframe.empty:
        st.warning("No raw dataset or health data element records are available for analysis.")
        return

    data_elements = sorted(dataframe["data_element_name"].dropna().astype(str).unique())
    org_units = sorted(dataframe["org_unit"].dropna().astype(str).unique())
    element_col, facility_col, aggregation_col = st.columns([1.4, 1.2, 1])
    selected_elements = element_col.multiselect(
        "Health or dataset data elements",
        options=data_elements,
        default=data_elements[: min(len(data_elements), 4)],
    )
    selected_org_units = facility_col.multiselect(
        "Facilities",
        options=org_units,
        default=org_units[: min(len(org_units), 5)],
    )
    aggregation = aggregation_col.selectbox(
        "Aggregation",
        options=["Mean", "Sum", "Maximum", "Minimum", "Median"],
        key="health_analysis_aggregation",
    )

    filtered = dataframe.copy()
    if selected_elements:
        filtered = filtered[filtered["data_element_name"].isin(selected_elements)]
    if selected_org_units:
        filtered = filtered[filtered["org_unit"].astype(str).isin(selected_org_units)]
    if filtered.empty or not selected_elements:
        st.warning("Select at least one data element and one facility.")
        return

    aggregation_name = _aggregation_method(aggregation)
    metric_cols = st.columns(4)
    metric_cols[0].metric("Records", len(filtered))
    metric_cols[1].metric("Facilities", filtered["org_unit"].nunique())
    metric_cols[2].metric("Periods", filtered["period"].nunique())
    metric_cols[3].metric("Data Elements", filtered["data_element_name"].nunique())

    period_summary = (
        filtered.groupby(["period_date", "data_element_name"], as_index=False)["value"]
        .agg(aggregation_name)
        .sort_values("period_date")
    )
    period_wide = period_summary.pivot_table(
        index="period_date",
        columns="data_element_name",
        values="value",
        aggfunc=aggregation_name,
    )
    st.markdown("#### Health/Data Element Time Series")
    st.line_chart(period_wide, use_container_width=True)

    facility_summary = filtered.pivot_table(
        index="org_unit",
        columns="data_element_name",
        values="value",
        aggfunc=aggregation_name,
    ).sort_index()
    st.markdown("#### Facility Comparison")
    st.bar_chart(facility_summary, use_container_width=True)

    summary_col, monthly_col = st.columns(2)
    with summary_col:
        st.markdown("#### Summary Statistics")
        summary = (
            filtered.groupby("data_element_name")["value"]
            .agg(["count", "mean", "sum", "min", "max"])
            .reset_index()
        )
        st.dataframe(summary, use_container_width=True, hide_index=True)
    with monthly_col:
        st.markdown("#### Monthly Pattern")
        monthly = filtered.pivot_table(
            index="period_month",
            columns="data_element_name",
            values="value",
            aggfunc="mean",
        ).sort_index()
        st.line_chart(monthly, use_container_width=True)

    st.markdown("#### Health/Data Element Records")
    st.dataframe(
        filtered[["period", "org_unit", "data_element_name", "value"]]
        .sort_values(["period", "org_unit", "data_element_name"])
        .head(1000),
        use_container_width=True,
    )


def _render_climate_health_comparison(result: WorkflowResult) -> None:
    climate_frame = _prepare_analysis_frame(result.calculated_dataframe)
    health_frame = _prepare_health_wide_frame(result.raw_dataframe)
    if climate_frame.empty or health_frame.empty:
        st.warning("Climate and health/dataset records are both required for comparison.")
        return

    merged = climate_frame.merge(health_frame, on=["period", "org_unit", "period_date"], how="inner")
    if merged.empty:
        st.warning("No matching period/facility records were found between climate and health data.")
        return

    climate_columns = [
        column
        for column in climate_frame.select_dtypes(include="number").columns
        if column not in {"period_year", "period_month"}
    ]
    health_columns = [column for column in health_frame.columns if column.startswith("health__")]
    if not climate_columns or not health_columns:
        st.warning("Select data with numeric climate variables and numeric health/data element values.")
        return

    climate_col, health_col, facility_col = st.columns([1.1, 1.3, 1.2])
    selected_climate = climate_col.selectbox("Climate variable or indicator", options=climate_columns)
    selected_health = health_col.selectbox(
        "Health or dataset data element",
        options=health_columns,
        format_func=lambda column: column.removeprefix("health__"),
    )
    org_units = sorted(merged["org_unit"].dropna().astype(str).unique())
    selected_org_units = facility_col.multiselect(
        "Facilities",
        options=org_units,
        default=org_units[: min(len(org_units), 5)],
        key="comparison_facilities",
    )

    filtered = merged.copy()
    if selected_org_units:
        filtered = filtered[filtered["org_unit"].astype(str).isin(selected_org_units)]
    filtered = filtered.dropna(subset=[selected_climate, selected_health])
    if filtered.empty:
        st.warning("The selected climate and health values do not overlap after filtering.")
        return

    correlation = filtered[[selected_climate, selected_health]].corr().iloc[0, 1]
    metric_cols = st.columns(4)
    metric_cols[0].metric("Matched Records", len(filtered))
    metric_cols[1].metric("Facilities", filtered["org_unit"].nunique())
    metric_cols[2].metric("Periods", filtered["period"].nunique())
    metric_cols[3].metric("Correlation", f"{correlation:.3f}" if pd.notna(correlation) else "N/A")

    scatter_data = filtered.rename(
        columns={
            selected_climate: "Climate",
            selected_health: "Health",
        }
    )
    st.markdown("#### Climate vs Health Scatter")
    st.scatter_chart(scatter_data, x="Climate", y="Health", color="org_unit", use_container_width=True)

    st.markdown("#### Combined Time Series")
    time_series = (
        filtered.groupby("period_date", as_index=False)[[selected_climate, selected_health]]
        .mean()
        .sort_values("period_date")
        .rename(columns={selected_health: selected_health.removeprefix("health__")})
    )
    st.line_chart(time_series.set_index("period_date"), use_container_width=True)

    st.markdown("#### Correlation Matrix")
    comparison_columns = climate_columns + health_columns
    correlation_matrix = filtered[comparison_columns].corr(numeric_only=True).round(3)
    correlation_matrix = correlation_matrix.loc[climate_columns, health_columns]
    correlation_matrix.columns = [column.removeprefix("health__") for column in correlation_matrix.columns]
    st.dataframe(correlation_matrix, use_container_width=True)

    st.markdown("#### Matched Comparison Records")
    preview = filtered[["period", "org_unit", selected_climate, selected_health]].rename(
        columns={selected_health: selected_health.removeprefix("health__")}
    )
    st.dataframe(preview.sort_values(["period", "org_unit"]).head(1000), use_container_width=True)


def _prepare_analysis_frame(dataframe: pd.DataFrame) -> pd.DataFrame:
    if dataframe.empty or "period" not in dataframe.columns or "org_unit" not in dataframe.columns:
        return pd.DataFrame()

    prepared = _add_period_columns(dataframe)
    prepared = prepared.dropna(subset=["period_date"])
    return prepared


def _prepare_health_analysis_frame(dataframe: pd.DataFrame) -> pd.DataFrame:
    required_columns = {"period", "org_unit", "data_element_name", "value"}
    if dataframe.empty or not required_columns.issubset(dataframe.columns):
        return pd.DataFrame()

    prepared = dataframe.copy()
    prepared["value"] = pd.to_numeric(prepared["value"], errors="coerce")
    prepared = prepared.dropna(subset=["value", "data_element_name"])
    if prepared.empty:
        return pd.DataFrame()
    prepared = _add_period_columns(prepared)
    return prepared.dropna(subset=["period_date"])


def _prepare_health_wide_frame(dataframe: pd.DataFrame) -> pd.DataFrame:
    prepared = _prepare_health_analysis_frame(dataframe)
    if prepared.empty:
        return pd.DataFrame()

    pivot = prepared.pivot_table(
        index=["period", "org_unit", "period_date"],
        columns="data_element_name",
        values="value",
        aggfunc="mean",
    ).reset_index()
    pivot.columns.name = None
    pivot = pivot.rename(
        columns={
            column: f"health__{column}"
            for column in pivot.columns
            if column not in {"period", "org_unit", "period_date"}
        }
    )
    return pivot


def _add_period_columns(dataframe: pd.DataFrame) -> pd.DataFrame:
    prepared = dataframe.copy()
    prepared["period"] = prepared["period"].astype(str)
    prepared["period_year"] = pd.to_numeric(prepared["period"].str[:4], errors="coerce")
    prepared["period_month"] = pd.to_numeric(prepared["period"].str[4:6], errors="coerce")
    prepared["period_date"] = pd.to_datetime(
        {
            "year": prepared["period_year"],
            "month": prepared["period_month"],
            "day": 1,
        },
        errors="coerce",
    )
    return prepared


def _aggregation_method(label: str) -> str:
    return {
        "Mean": "mean",
        "Sum": "sum",
        "Maximum": "max",
        "Minimum": "min",
        "Median": "median",
    }[label]


def _attach_log_handler(context: ApplicationContext) -> StreamlitLogHandler:
    handler = StreamlitLogHandler(st.session_state["log_messages"])
    handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
    context.logger.addHandler(handler)
    return handler


if __name__ == "__main__":
    render()
