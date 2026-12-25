"""Scoped retirement of superseded Matrix diagnostics and controls."""
MATRIX_DIAGNOSTICS = (
    ("dimensions", "Matrix dimensions"),
    ("matrix_mode", "2D matrix mode"),
    ("segment", "Selected segment"),
    ("segment_count", "2D segment count"),
)
RETIRED_DIAGNOSTICS = ("version", "count")
RETIRED_OFFSETS = ("morning_start","morning_end","evening_start","evening_end")

def retired_entities(entries, entry_id, mac):
    """Return only exact retired Matrix entity IDs for the current entry."""
    unique_ids = {f"{mac}_{key}" for key in RETIRED_DIAGNOSTICS}
    offsets = {f"{mac}_{key}" for key in RETIRED_OFFSETS}
    return [e.entity_id for e in entries
            if e.config_entry_id == entry_id and e.platform == "matrix_display"
            and ((e.entity_id.startswith("sensor.") and e.unique_id in unique_ids)
                 or (e.entity_id.startswith("number.") and e.unique_id in offsets))]
