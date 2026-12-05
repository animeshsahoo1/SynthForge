# Rules (requirement 10)

Rules sit in the canonical schema's `rules` list. Every type is checked by the validator (`rule:<rule_id>`), kept true by the generator, broken on purpose by `INCONSISTENT_FIELD_COMBINATION`, and re-checked by the generator's independent conformance check.

| Type | Means | Example |
|---|---|---|
| `compare` | `left <op> right` | end date after start date |
| `derived_product` | target = product of operands | line_total = qty x unit_price |
| `derived_sum` | target = sum of a child field over the row's children | order_total = sum of line totals |
| `conditional_required` | `field` required when `when.field` is in `when.in` (optionally empty otherwise) | coupon_code when channel is WEB |
| `min_age` | `field` is at least `years` before `reference` | birth date 18 years before signup |
| `max_duration_minutes` | `end - start <= value` minutes | session no longer than 90 minutes |
| `status_dependent` | per status value: `required`, `empty` and `allowed` fields | SHIPPED needs shipped_at; CANCELLED has no shipped_at and payment REFUNDED or VOIDED |

```json
{"rule_id": "R05", "type": "status_dependent", "entity": "orders", "field": "status",
 "cases": [{"in": ["SHIPPED", "DELIVERED"], "required": ["shipped_at"]},
           {"in": ["CANCELLED"], "empty": ["shipped_at"], "allowed": {"payment_state": ["REFUNDED", "VOIDED"]}}]}
```

Every case whose `in` holds the row's status applies; a row that matches no case is unconstrained. An empty value is never "outside" an `allowed` list (emptiness is the field's own `required` check). A violation removes a required value, picks an enum value outside the allowed list, or switches the status to one whose case the row then breaks.
