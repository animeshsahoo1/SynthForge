"""MALFORMED_JSON, WRONG_CONTENT_TYPE and MISSING_REQUIRED_HEADER: the request is wrong around a valid body.

The row keeps its valid body and carries an ``_envelope`` tag; the API provider turns the tag into headers and raw text.
"""
from ...ledger import LedgerEntry, record_ref
from ..base import Defect
from ..registry import register

JSON_TYPE = "application/json"


class EnvelopeDefect(Defect):
    scope = "record"
    status = 400  # what the server should answer

    def parts(self, planned) -> tuple[str, str, str, dict]:
        """(field, original, injected, envelope) for the ledger and the request."""
        raise NotImplementedError

    def is_eligible(self, ctx, planned, row) -> bool:
        return "_envelope" not in row

    def apply(self, ctx, planned) -> list:
        row, entity = ctx.row(planned), ctx.schema.entity(planned.entity)
        field, original, injected, envelope = self.parts(planned)
        row["_envelope"] = envelope
        return [LedgerEntry(planned.rule_id, self.case_class, self.defect_id, entity.name, self.check,
                            record_ref=record_ref(row, entity), field=field, original_value=original,
                            injected_value=injected, notes=f"expected status {self.status}", row=row)]


@register
class MalformedJson(EnvelopeDefect):
    defect_id, check, status = "MALFORMED_JSON", "malformed_json", 400
    VARIANTS = ("trailing_comma", "truncated", "single_quotes", "unquoted_key")

    def parts(self, planned):
        variant = str(planned.params.get("variant") or "trailing_comma")
        if variant not in self.VARIANTS:
            variant = "trailing_comma"
        return "body", "valid JSON", variant, {"malformed": variant}

@register
class WrongContentType(EnvelopeDefect):
    defect_id, check, status = "WRONG_CONTENT_TYPE", "content_type", 415

    def parts(self, planned):
        value = str(planned.params.get("value") or "text/plain")
        if value == JSON_TYPE:
            value = "text/plain"
        return "headers.Content-Type", JSON_TYPE, value, {"headers": {"Content-Type": value}}

@register
class MissingRequiredHeader(EnvelopeDefect):
    defect_id, check, status = "MISSING_REQUIRED_HEADER", "missing_header", 400

    def parts(self, planned):
        name = str(planned.params.get("header") or "Idempotency-Key")
        return f"headers.{name}", name, "", {"drop_headers": [name]}
