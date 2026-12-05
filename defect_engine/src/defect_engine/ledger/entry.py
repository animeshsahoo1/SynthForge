from dataclasses import dataclass, field

COLUMNS = ["ledger_id", "pack_id", "config_rule_id", "case_class", "defect_id", "entity", "record_ref",
           "record_position", "field", "original_value", "injected_value", "expected_check", "notes"]


@dataclass
class LedgerEntry:
    config_rule_id: str
    case_class: str
    defect_id: str
    entity: str
    expected_check: str
    record_ref: str = ""
    record_position: str = ""
    field: str = ""
    original_value: str = ""
    injected_value: str = ""
    notes: str = ""
    ledger_id: str = ""
    pack_id: str = ""
    # Not a column: the altered row object, used to assign the final position. None = nothing left to locate.
    row: object = None

    def as_record(self) -> dict:
        return {c: getattr(self, c) for c in COLUMNS}
