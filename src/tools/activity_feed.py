"""Turn application_events rows into the table rows shown on Overview and Activity."""

EVENT_LABELS = {
    "created": "Application created",
    "status_changed": "Status changed",
    "details_updated": "Details updated",
    "analysis_run": "Analysis run",
}
NOT_SPECIFIED = "not specified"


def activity_rows(events: list[dict]) -> list[dict]:
    """One display row per event, in the order given (the store returns newest first)."""
    return [
        {
            "When": (event.get("created_at") or "")[:16],
            "Company": event.get("company") or NOT_SPECIFIED,
            "Role": event.get("role") or NOT_SPECIFIED,
            "Event": EVENT_LABELS.get(event.get("event_type"), event.get("event_type") or ""),
            "Detail": event.get("detail") or "",
        }
        for event in events
    ]
