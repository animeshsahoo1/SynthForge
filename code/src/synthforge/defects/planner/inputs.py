"""Form-style bad inputs: the ways people really mistype into a form, each caught by one expected check.

Off unless the config sets "bad_inputs": "within_budget" (one field per style, as far as the percentages have room
after the rows already asked for) or "all" (every style on every field it fits, whatever the percentages say).
The cases are added to whatever else the config or the profile plans. One style is not bad input: text of exactly
max_length multi-byte characters is a boundary value that must pass, because lengths count characters, not bytes.
"""
import copy

from ..adapters.config import DefectRule
from ..ledger.format import format_value
from .allocate import Shortfall, entity_of
from .autotarget import usable
from .coverage import open_fields
from .precedence import budget, resolve

MODES = ("off", "within_budget", "all")
TEXT = {"string", "text"}
BLANKABLE = {"string", "text", "category", "email", "url"}
EMAILS = {"email_no_at": "<local>.<domain>", "email_no_domain": "<local>@", "email_no_local": "@<domain>",
          "email_two_ats": "<local>@@<domain>"}
URLS = {"url_no_scheme": "example.com", "url_bad_scheme": "htp://example.com"}
CHARACTERS = {"chars_markup": "<>", "chars_digits": "42", "chars_accented": "é"}


def mode(config) -> str:
    chosen = config.raw.get("bad_inputs", "off")
    if chosen not in MODES:
        raise ValueError(f"bad_inputs must be one of {', '.join(MODES)}, not {chosen!r}")
    return chosen


def styles(f):
    """(style, defect id, params) of every form-style input that can be tried on one field."""
    if f.enum or (f.type == "array" and f.items and f.items.enum):
        for style in ("wrong_case", "padded"):
            yield f"enum_{style}", "INVALID_ENUM", {"style": style}
    if f.required and f.type in BLANKABLE:
        yield "blank_spaces", "BLANK_VALUE", {"value": "   "}
        yield "blank_tab", "BLANK_VALUE", {"value": "\t"}
    for kind, templates in (("email", EMAILS), ("url", URLS)):
        if f.type == kind:
            for style, template in templates.items():
                yield style, "INVALID_TYPE", {"variants": {kind: [template]}}
    if f.type in TEXT and f.pattern:
        for style, chars in CHARACTERS.items():
            yield style, "ILLEGAL_CHARACTERS", {"chars": chars}
    if f.type in TEXT and f.max_length and not f.pattern and not f.enum:
        yield "multibyte_max_length", "BOUNDARY_VALUE", {"side": "max_length", "text": "multibyte"}


def _asked(ctx, config, entity: str, case_class: str) -> int:
    """Rows of one class already asked for by name on an entity (weighted rules share what is left)."""
    size = len(ctx.originals[entity])
    total = 0
    if case_class == "boundary_valid":
        total += sum(entity_of(c, ctx.schema) == entity for c in config.boundary_cases)
    for rule in config.defects:
        if ctx.catalog[rule.defect_id].case_class != case_class or entity_of(rule, ctx.schema) != entity:
            continue
        if rule.record_positions:
            total += len(rule.record_positions)
        elif rule.count is not None:
            total += rule.count
        elif rule.percentage is not None:
            total += budget(size, rule.percentage)
    return total


def _found(ctx, entity):
    """{style: [rule, ...]} for the fields of one entity where a clean row can take it; and the (field, style) that none can."""
    found, never = {}, []
    for path, f in open_fields(ctx.schema, entity):
        for style, defect_id, params in styles(f):
            rule = DefectRule("IN", defect_id, {"entity": entity.name, "field": path}, count=1, params=dict(params))
            if usable(ctx, rule, entity.name):
                found.setdefault(style, []).append(rule)
            else:
                never.append((path, style))
    return found, never


def expand(ctx, config, profile: dict, how: str) -> tuple:
    """(config with the input cases added, shortfalls, [(rule id, style)])."""
    out = copy.copy(config)
    out.defects, out.boundary_cases = list(config.defects), list(config.boundary_cases)
    shortfalls, chosen = [], []
    for entity in ctx.schema.entities:
        if not ctx.originals.get(entity.name):
            continue
        found, never = _found(ctx, entity)
        if how == "all":
            picked = [(style, rule) for style, rules in found.items() for rule in rules]
            if never:
                listed = ", ".join(f"{style} on {path}" for path, style in never)
                shortfalls.append(Shortfall("INPUTS", "BAD_INPUTS", len(picked) + len(never), len(picked),
                                            f"{entity.name}: no clean row can take {listed}"))
        else:
            size = len(ctx.originals[entity.name])
            left = {c: budget(size, resolve(config.quality_mix, profile, entity.name, c)[0])
                    - _asked(ctx, config, entity.name, c) for c in ("bad", "boundary_valid")}
            names = list(found)
            ctx.rng("inputs", entity.name).shuffle(names)
            picked, skipped = [], []
            for style in names:
                rules = list(found[style])
                ctx.rng("inputs", entity.name, style).shuffle(rules)
                case_class = ctx.catalog[rules[0].defect_id].case_class
                if left[case_class] > 0:
                    left[case_class] -= 1
                    picked.append((style, rules[0]))
                else:
                    skipped.append(style)
            if skipped:
                shortfalls.append(Shortfall("INPUTS", "BAD_INPUTS", len(names), len(picked),
                                            f"{entity.name}: no room in the percentages for {', '.join(skipped)}; "
                                            'set "bad_inputs": "all" to include every style'))
        for style, rule in picked:
            rule.id = f"IN{len(chosen) + 1:03d}"
            boundary = rule.defect_id == "BOUNDARY_VALUE"
            if boundary:
                rule.count = None
            (out.boundary_cases if boundary else out.defects).append(rule)
            chosen.append((rule.id, style))
    return out, shortfalls, chosen


def link(chosen: list, ledger: list) -> None:
    """Name the input style in the notes of its ledger rows."""
    names = dict(chosen)
    for entry in ledger:
        if entry.config_rule_id in names:
            entry.notes = "; ".join(filter(None, (entry.notes, f"input style {names[entry.config_rule_id]}")))


def table(chosen: list, ledger: list) -> list:
    """The inputs with the values actually written, for the preview and the report."""
    names = dict(chosen)
    return [{"style": names[e.config_rule_id], "rule_id": e.config_rule_id, "case_class": e.case_class,
             "entity": e.entity, "field": e.field, "record_ref": e.record_ref,
             "record_position": e.record_position, "value": format_value(e.injected_value),
             "expected_check": e.expected_check} for e in ledger if e.config_rule_id in names]
