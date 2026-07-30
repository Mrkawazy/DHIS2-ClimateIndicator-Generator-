# Developer Documentation

## Architecture

The application follows a layered structure.

For day-to-day maintenance, troubleshooting, and extension guidance, start with `docs/maintenance_guide.md`.

- `clients/`: low-level HTTP communication with DHIS2.
- `config/`: typed settings and config loaders.
- `domain/`: shared dataclasses for cross-layer contracts.
- `indicators/`: JSON-backed formula catalog, dependency ordering, and calculation logic.
- `infrastructure/`: logging, SQLite state, and repositories.
- `services/`: business workflows for metadata, downloads, uploads, completion, analytics, and orchestration.
- `streamlit_app.py`: Streamlit interface and session-driven workflow execution.
- `ui/`: reserved UI package namespace.

## Design choices

- Formulas are externalized to JSON so indicator logic is data-driven.
- SymPy expressions are compiled to NumPy-aware functions for vectorized execution.
- NetworkX resolves inter-indicator dependencies and guards against cycles.
- SQLite stores lightweight local state instead of introducing a heavier application database.
- The Streamlit layer stays thin and delegates all business operations to services and the orchestration layer.

## Extending formulas

1. Add a new definition to config/indicators.json.
2. Provide `required_inputs` and any `depends_on` entries.
3. Set `enabled` to `true` when the formula is ready.
4. Ensure any new raw variables are covered in settings.json `variable_aliases`.

## Extending metadata behavior

- Adjust config/metadata_templates.yaml to change default data element properties.
- Enhance `MetadataService` if your implementation requires custom group assignment, legends, option sets, or additional attributes.

## Error handling model

- Requests use centralized retry behavior.
- Upload failures trigger best-effort rollback for already posted indicator values.
- The orchestrator raises blocking failures upward to the UI while preserving logs.

## Testing guidance

Run the test suite with:

```powershell
pytest
```

For syntax verification only:

```powershell
python -m compileall src tests
```
