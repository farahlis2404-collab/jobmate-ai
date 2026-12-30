"""The one list of application statuses. The UI, CLI, database and workflows all use these values.

Older builds used `interview` and `closed`. `normalise_status` maps them to the canonical values,
and the database migration (schema version 2) rewrites stored rows the same way.
"""

STATUS_INTERESTED = "interested"
STATUS_APPLIED = "applied"
STATUS_FOLLOWED_UP = "followed_up"
STATUS_INTERVIEWING = "interviewing"
STATUS_OFFER = "offer"
STATUS_REJECTED = "rejected"
STATUS_WITHDRAWN = "withdrawn"

CANONICAL_STATUSES = (
    STATUS_INTERESTED,
    STATUS_APPLIED,
    STATUS_FOLLOWED_UP,
    STATUS_INTERVIEWING,
    STATUS_OFFER,
    STATUS_REJECTED,
    STATUS_WITHDRAWN,
)

# Legacy value -> canonical value. `closed` meant the role was no longer open to the applicant,
# which the closed group on the dashboard already treats the same as withdrawn.
LEGACY_STATUS_MAP = {
    "interview": STATUS_INTERVIEWING,
    "closed": STATUS_WITHDRAWN,
}


def normalise_status(value):
    """Return the canonical status for a legacy value. Unknown or canonical values pass through unchanged."""
    if isinstance(value, str):
        return LEGACY_STATUS_MAP.get(value.strip(), value)
    return value


def is_canonical(value) -> bool:
    return value in CANONICAL_STATUSES


def canonical_records(records: list[dict]) -> list[dict]:
    """Copies of the records with legacy statuses replaced. The input list and dicts are not changed."""
    return [
        {**record, "status": normalise_status(record["status"])} if "status" in record else dict(record)
        for record in records
    ]
