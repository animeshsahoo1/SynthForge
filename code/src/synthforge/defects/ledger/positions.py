"""Final record positions and ledger order, assigned after every removal and append."""


def finalise(entries: list, rows: dict, schema, config, pack_id: str) -> list:
    """Order: boundary and anomaly rows, then orphans, then the rest by entity, config rule and position."""
    position = {id(row): n for entity in rows.values() for n, row in enumerate(entity, 1)}
    entity_order = {e.name: n for n, e in enumerate(schema.entities)}
    rule_order = {r.id: n for n, r in enumerate([*config.boundary_cases, *config.defects])}
    for entry in entries:
        if entry.row is not None:
            entry.record_position = str(position[id(entry.row)])

    def key(entry):
        at = int(entry.record_position or 0)
        if entry.case_class != "bad":
            return 0, 0, rule_order.get(entry.config_rule_id, 0), at
        if entry.defect_id == "ORPHAN_RECORD":
            return 1, rule_order.get(entry.config_rule_id, 0), 0, at
        return 2, entity_order.get(entry.entity, 0), rule_order.get(entry.config_rule_id, 0), at

    ordered = sorted(entries, key=key)
    for n, entry in enumerate(ordered, 1):
        entry.ledger_id = f"L{n:04d}"
        entry.pack_id = pack_id
    return ordered
