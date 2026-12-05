"""One defect per row, and no defect that would hide another on a related row.

A parent whose derived sum is broken needs all its lines untouched, because the sum check is skipped for a
parent whose lines have any finding.
"""


class Locks:
    def __init__(self, schema, rows: dict):
        self.used: set = set()  # rows carrying a defect, serving as a source, removed or orphaned
        self.clean: set = set()  # rows that must stay untouched
        self._children = {}  # (rule_id, parent index) -> child (entity, index)
        for rule in schema.rules:
            if rule["type"] != "derived_sum":
                continue
            rel = schema.relationship(rule["relationship"])
            by_key = {}
            for i, row in enumerate(rows.get(rel.child, [])):
                by_key.setdefault(tuple(row.get(k) for k in rel.child_key), []).append((rel.child, i))
            for i, row in enumerate(rows.get(rel.parent, [])):
                self._children[rule["rule_id"], i] = by_key.get(tuple(row.get(k) for k in rel.parent_key), [])

    def children(self, planned, index) -> list:
        return self._children.get((planned.rule, index), [])

    def free(self, planned, index) -> bool:
        key = (planned.entity, index)
        if key in self.used or key in self.clean:
            return False
        return not any(c in self.used for c in self.children(planned, index))

    def take(self, planned, index) -> None:
        self.used.add((planned.entity, index))
        self.clean.update(self.children(planned, index))
