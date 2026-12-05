"""Scoped retirement of diagnostics now owned by native WLED."""
MATRIX_DIAGNOSTICS = (
    ("dimensions", "Matrix dimensions"),
    ("matrix_mode", "2D matrix mode"),
    ("segment", "Selected segment"),
    ("segment_count", "2D segment count"),
)
RETIRED_DIAGNOSTICS = ("version", "count")

def retired_entities(entries, entry_id, mac):
    """Return only exact retired Matrix sensor IDs for the current config entry."""
    unique_ids = {f"{mac}_{key}" for key in RETIRED_DIAGNOSTICS}
    return [e.entity_id for e in entries
            if e.config_entry_id == entry_id and e.platform == "matrix_display"
            and e.entity_id.startswith("sensor.") and e.unique_id in unique_ids]
