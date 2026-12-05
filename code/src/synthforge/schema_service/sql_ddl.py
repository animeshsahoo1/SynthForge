"""Import SQL DDL (``CREATE TABLE``) into the canonical ``Schema``.

SQL cannot say everything the canonical schema can. Whatever is guessed (a UUID from a
comment, an email from a column name) or left out (rules that need more than a CHECK) is
listed in the ``ImportReport`` so nothing is silent.
"""

from __future__ import annotations

import re
from typing import Any, Optional

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError

from synthforge.model import Schema

from .canonical import SchemaImportError
from .result import ImportReport, ImportResult

_STRING_TYPES = {"VARCHAR", "CHAR", "NVARCHAR", "NCHAR", "BPCHAR"}
_INT_TYPES = {"INT", "BIGINT", "SMALLINT", "TINYINT", "MEDIUMINT"}
_DECIMAL_TYPES = {"DECIMAL", "NUMERIC"}
_FLOAT_TYPES = {"FLOAT", "DOUBLE", "REAL"}
_TIME_TYPES = {"TIMESTAMP", "DATETIME", "TIMESTAMPTZ", "TIMESTAMPLTZ"}
_COMPARE = {exp.GTE: ">=", exp.GT: ">", exp.LTE: "<=", exp.LT: "<"}
_NOT_COLUMN = {"constraint", "primary", "foreign", "unique", "check", "key", "index"}


def import_sql(text: str, schema_id: str = "imported_sql", schema_version: str = "1.0.0",
               title: str = "") -> ImportResult:
    """Parse DDL text. Raises ``SchemaImportError`` for non-DDL statements or syntax errors."""
    report = ImportReport()
    try:
        statements = [s for s in sqlglot.parse(text) if s is not None]
    except ParseError as exc:
        raise SchemaImportError([f"(sql) {str(exc).splitlines()[0]}"]) from exc

    comments = _column_comments(text)
    tables: list[exp.Create] = []
    for stmt in statements:
        if isinstance(stmt, exp.Create) and (stmt.args.get("kind") or "").upper() == "TABLE":
            tables.append(stmt)
        elif isinstance(stmt, exp.Create):
            report.skip(f"{stmt.args.get('kind')} statement ignored (only tables are imported)")
        else:
            raise SchemaImportError([f"(sql) only CREATE TABLE is accepted, found {type(stmt).__name__.upper()}"])
    if not tables:
        raise SchemaImportError(["(sql) no CREATE TABLE statement found"])

    entities: list[dict] = []
    foreign_keys: list[tuple[str, list[str], str, list[str]]] = []  # child, child cols, parent, parent cols
    raw_rules: list[tuple[str, Optional[str], exp.Expression]] = []  # table, constraint name, expression
    for create in tables:
        table = create.this.this.name
        entity, fks, checks = _read_table(table, create.this.expressions, comments, report)
        entities.append(entity)
        foreign_keys += fks
        raw_rules += checks

    relationships = _relationships(entities, foreign_keys)
    _inherit_from_parents(entities, relationships, report)
    rules = _rules(raw_rules, report)
    _note_commented_rules(text, rules, report)

    data = {"schema_id": schema_id, "schema_version": schema_version, "title": title,
            "entities": entities, "relationships": relationships, "rules": rules}
    from .canonical import load_canonical  # last step: the same validation as a canonical file
    return ImportResult(load_canonical(data), report)


# ---- comments (line pass: sqlglot's comment handling is fragile) ------------------------------

def _column_comments(text: str) -> dict[tuple[str, str], str]:
    """Trailing ``-- comment`` of each column line, keyed by (table, column)."""
    found: dict[tuple[str, str], str] = {}
    table = None
    for line in text.splitlines():
        m = re.match(r"\s*create\s+table\s+(?:if\s+not\s+exists\s+)?[\"`]?(\w+)", line, re.I)
        if m:
            table = m.group(1)
            continue
        if table is None:
            continue
        if re.match(r"\s*\)\s*;?\s*(--.*)?$", line):
            table = None
            continue
        col = re.match(r"\s*[\"`]?([A-Za-z_]\w*)[\"`]?\s+[A-Za-z]", line)
        if col and col.group(1).lower() not in _NOT_COLUMN and "--" in line:
            found[(table, col.group(1))] = line.split("--", 1)[1].strip()
    return found


# ---- one table -------------------------------------------------------------------------------

def _read_table(table: str, items: list, comments: dict, report: ImportReport):
    columns: list[dict] = []
    primary: list[str] = []
    unique: list[str] = []
    fks: list[tuple[str, list[str], str, list[str]]] = []
    checks: list[tuple[str, Optional[str], exp.Expression]] = []

    for item in items:
        if isinstance(item, exp.ColumnDef):
            col = _read_column(table, item, comments.get((table, item.name), ""), report)
            columns.append(col["field"])
            primary += [item.name] if col["primary"] else []
            unique += [item.name] if col["unique"] else []
            if col["references"]:
                fks.append((table, [item.name], col["references"][0], col["references"][1]))
            checks += [(table, None, c) for c in col["extra_checks"]]
        elif isinstance(item, exp.Constraint):
            name = item.name
            for kind in item.expressions:
                if isinstance(kind, exp.PrimaryKey):
                    primary += [i.name for i in kind.expressions]
                elif isinstance(kind, exp.UniqueColumnConstraint):
                    cols = [i.name for i in kind.this.expressions]
                    if len(cols) == 1:
                        unique += cols
                    else:
                        report.skip(f"{table}.{name}: composite UNIQUE {cols} is not imported")
                elif isinstance(kind, exp.ForeignKey):
                    ref = kind.args["reference"].this
                    fks.append((table, [i.name for i in kind.expressions], ref.this.name,
                                [i.name for i in ref.expressions]))
                elif isinstance(kind, exp.CheckColumnConstraint):
                    checks.append((table, name, kind.this))
        elif isinstance(item, exp.PrimaryKey):
            primary += [i.name for i in item.expressions]
        elif isinstance(item, exp.ForeignKey):
            ref = item.args["reference"].this
            fks.append((table, [i.name for i in item.expressions], ref.this.name, [i.name for i in ref.expressions]))

    for col in columns:
        if col["name"] in primary:
            col["required"] = True
        if col["name"] in unique:
            col["unique"] = True
    return {"name": table, "primary_key": primary, "fields": columns}, fks, checks


def _read_column(table: str, node: exp.ColumnDef, comment: str, report: ImportReport) -> dict:
    name = node.name
    dtype = node.args["kind"]
    kind, args = dtype.this.name, [p.this.this for p in dtype.expressions if isinstance(p, exp.DataTypeParam)]
    field: dict[str, Any] = {"name": name, "type": _canonical_type(table, name, kind, args, comment, report)}
    if kind in _STRING_TYPES and args:
        field["max_length"] = int(args[0])
    if kind in _DECIMAL_TYPES and len(args) > 1:
        field["scale"] = int(args[1])
    elif field["type"] == "decimal":
        field["scale"] = 2

    primary = unique = False
    references = None
    extra_checks: list[exp.Expression] = []
    for constraint in node.args.get("constraints") or []:
        k = constraint.args["kind"]
        if isinstance(k, exp.NotNullColumnConstraint):
            field["required"] = True
        elif isinstance(k, exp.PrimaryKeyColumnConstraint):
            primary = True
        elif isinstance(k, exp.UniqueColumnConstraint):
            unique = True
        elif isinstance(k, exp.DefaultColumnConstraint):
            field["default"] = _literal(k.this)
        elif isinstance(k, exp.Reference):
            references = (k.this.this.name, [i.name for i in k.this.expressions])
        elif isinstance(k, exp.CheckColumnConstraint):
            if not _column_check(field, k.this):
                extra_checks.append(k.this)

    pattern = re.search(r"pattern\s+(.+?)\s*$", comment, re.I)  # the rest of the comment: a pattern may hold spaces
    if pattern:
        field["pattern"] = pattern.group(1)
    if field["type"] == "category":
        field.pop("max_length", None)
    if field["type"] == "uuid":
        field.pop("max_length", None)
    return {"field": field, "primary": primary, "unique": unique, "references": references,
            "extra_checks": extra_checks, "name": name}


def _canonical_type(table: str, name: str, kind: str, args: list, comment: str, report: ImportReport) -> str:
    where = f"{table}.{name}"
    if kind in _STRING_TYPES:
        if re.search(r"\buuid\b", comment, re.I):
            report.guess(f"{where}: type uuid, from the comment '{comment}'")
            return "uuid"
        if name.lower().endswith("email"):
            report.guess(f"{where}: type email, guessed from the column name")
            return "email"
        if name.lower() in ("website", "url") or name.lower().endswith(("_url", "_website")):
            report.guess(f"{where}: type url, guessed from the column name")
            return "url"
        return "string"
    if kind == "UUID":
        return "uuid"
    if kind in _INT_TYPES:
        return "integer"
    if kind in _DECIMAL_TYPES:
        return "decimal"
    if kind in _FLOAT_TYPES:
        report.guess(f"{where}: {kind} imported as decimal with scale 2")
        return "decimal"
    if kind == "BOOLEAN":
        return "boolean"
    if kind == "DATE":
        return "date"
    if kind in _TIME_TYPES:
        return "timestamp"
    if kind in ("TEXT", "MEDIUMTEXT", "LONGTEXT"):
        return "text"
    report.guess(f"{where}: unknown SQL type {kind}, imported as string")
    return "string"


# ---- column-level CHECK ----------------------------------------------------------------------

def _literal(node: exp.Expression) -> Any:
    """A SQL literal as a Python value: number, bool, ISO text for DATE '...', or text."""
    if isinstance(node, exp.Boolean):
        return bool(node.this)
    if isinstance(node, exp.Null):
        return None
    if isinstance(node, exp.Neg):
        return -_literal(node.this)
    if isinstance(node, (exp.Cast, exp.TryCast)):
        return _literal(node.this)
    if isinstance(node, exp.Literal):
        if node.is_string:
            return node.this
        return float(node.this) if re.search(r"[.eE]", node.this) else int(node.this)
    raise ValueError("not a literal")


def _column_check(field: dict, check: exp.Expression) -> bool:
    """Apply a simple one-column CHECK (IN / BETWEEN / bound) to ``field``. False if it is not one."""
    try:
        if isinstance(check, exp.In) and isinstance(check.this, exp.Column) and check.this.name == field["name"]:
            field["enum"] = [_literal(v) for v in check.expressions]
            if field["type"] == "string":
                field["type"] = "category"
            return True
        if isinstance(check, exp.Between) and isinstance(check.this, exp.Column) and check.this.name == field["name"]:
            field["min"], field["max"] = _literal(check.args["low"]), _literal(check.args["high"])
            return True
        for cls, op in _COMPARE.items():
            if isinstance(check, cls) and isinstance(check.this, exp.Column) and check.this.name == field["name"]:
                bound = _literal(check.expression)
                if op in (">=", ">"):
                    field["min"] = bound + (1 if op == ">" and isinstance(bound, int) else 0)
                else:
                    field["max"] = bound - (1 if op == "<" and isinstance(bound, int) else 0)
                return True
    except ValueError:
        return False
    return False


# ---- relationships ---------------------------------------------------------------------------

def _relationships(entities: list[dict], fks: list[tuple]) -> list[dict]:
    by_name = {e["name"]: e for e in entities}
    out = []
    for n, (child, child_cols, parent, parent_cols) in enumerate(fks, start=1):
        if parent not in by_name:
            raise SchemaImportError([f"(sql) {child}: foreign key points at unknown table {parent!r}"])
        fields = {f["name"]: f for f in by_name[child]["fields"]}
        parent_cols = parent_cols or by_name[parent]["primary_key"]
        single_unique = len(child_cols) == 1 and fields[child_cols[0]].get("unique")
        one_to_one = single_unique or child_cols == by_name[child]["primary_key"]
        out.append({
            "relationship_id": f"REL{n}", "parent": parent, "parent_key": parent_cols,
            "child": child, "child_key": child_cols,
            "cardinality": "one_to_one" if one_to_one else "one_to_many",
            "optional_parent": not any(fields[c].get("required") for c in child_cols),
        })
    return out


def _inherit_from_parents(entities: list[dict], relationships: list[dict], report: ImportReport) -> None:
    """A foreign-key column holds the parent's key values, so it takes the parent's uuid type and pattern."""
    fields = {e["name"]: {f["name"]: f for f in e["fields"]} for e in entities}
    for rel in relationships:
        for child_col, parent_col in zip(rel["child_key"], rel["parent_key"]):
            child, parent = fields[rel["child"]][child_col], fields[rel["parent"]][parent_col]
            if parent["type"] == "uuid" and child["type"] == "string":
                child["type"] = "uuid"
                child.pop("max_length", None)
                report.guess(f"{rel['child']}.{child_col}: type uuid, copied from {rel['parent']}.{parent_col}")
            if parent.get("pattern") and not child.get("pattern") and child["type"] == "string":
                child["pattern"] = parent["pattern"]
                report.guess(f"{rel['child']}.{child_col}: pattern copied from {rel['parent']}.{parent_col}")


# ---- rules -----------------------------------------------------------------------------------

def _rules(raw: list[tuple], report: ImportReport) -> list[dict]:
    parsed = []
    for table, name, expression in raw:
        rule = _as_compare(expression) or _as_product(expression)
        if rule is None:
            report.skip(f"{table}.{name or 'CHECK'}: not imported (only compare and derived product are "
                        f"recovered from SQL): {expression.sql()[:80]}")
            continue
        parsed.append((table, name, rule))

    taken = {int(m.group(1)) for _, name, _ in parsed if name and (m := re.match(r"r(\d+)_", name, re.I))}
    counter = max(taken, default=0)
    out = []
    for table, name, rule in parsed:
        m = re.match(r"r(\d+)_", name or "", re.I)
        if m:
            rule_id = f"R{int(m.group(1)):02d}"
        else:
            counter += 1
            rule_id = f"R{counter:02d}"
        out.append({"rule_id": rule_id, "entity": table, **rule})
    return out


def _as_compare(expression: exp.Expression) -> Optional[dict]:
    """``a >= b`` on two columns, also as ``a IS NULL OR b IS NULL OR a >= b``."""
    if isinstance(expression, exp.Paren):
        expression = expression.this
    if isinstance(expression, exp.Or):
        for side, other in ((expression.this, expression.expression), (expression.expression, expression.this)):
            if _is_null_test(side):
                return _as_compare(other)
        return None
    for cls, op in _COMPARE.items():
        if isinstance(expression, cls) and isinstance(expression.this, exp.Column) \
                and isinstance(expression.expression, exp.Column):
            return {"type": "compare", "left": expression.this.name, "operator": op,
                    "right": expression.expression.name}
    return None


def _is_null_test(node: exp.Expression) -> bool:
    return isinstance(node, exp.Is) and isinstance(node.expression, exp.Null)


def _as_product(expression: exp.Expression) -> Optional[dict]:
    """``t = a * b``."""
    if isinstance(expression, exp.EQ) and isinstance(expression.this, exp.Column) \
            and isinstance(expression.expression, exp.Mul):
        mul = expression.expression
        if isinstance(mul.this, exp.Column) and isinstance(mul.expression, exp.Column):
            return {"type": "derived_product", "target": expression.this.name,
                    "operands": [mul.this.name, mul.expression.name]}
    return None


def _note_commented_rules(text: str, rules: list[dict], report: ImportReport) -> None:
    """Rules mentioned only in comments (e.g. ``-- R02 (not expressible as CHECK)``)."""
    have = {r["rule_id"] for r in rules}
    mentioned = {m.upper() for m in re.findall(r"--.*?\b(R\d+)\b", text, re.I)}
    already = " ".join(report.skipped)
    for rule_id in sorted(mentioned - have):
        if rule_id.lower() not in already.lower():
            report.skip(f"{rule_id}: mentioned in a comment, not imported (add it in the schema designer)")
