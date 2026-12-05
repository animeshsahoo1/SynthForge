import { z } from 'zod';

/** Canonical schema model (mirrors the organizers' canonical metadata JSON). Unknown keys are kept. */
export const FIELD_TYPES = [
  'integer', 'decimal', 'boolean', 'string', 'date', 'timestamp', 'uuid',
  'email', 'url', 'category', 'text', 'array', 'object',
] as const;
export type FieldType = (typeof FIELD_TYPES)[number];

export const FieldSchema: z.ZodType<Field> = z.lazy(() =>
  z.looseObject({
    name: z.string(),
    type: z.enum(FIELD_TYPES),
    required: z.boolean().optional(),
    unique: z.boolean().optional(),
    default: z.unknown().optional(),
    description: z.string().optional(),
    min: z.union([z.number(), z.string()]).optional(),
    max: z.union([z.number(), z.string()]).optional(),
    min_length: z.number().optional(),
    max_length: z.number().optional(),
    min_items: z.number().optional(),
    max_items: z.number().optional(),
    pattern: z.string().optional(),
    enum: z.array(z.string()).optional(),
    scale: z.number().optional(),
    items: z.looseObject({ type: z.string() }).optional(),
    fields: z.array(FieldSchema).optional(),
  }),
);
export interface Field {
  name: string;
  type: FieldType;
  required?: boolean;
  unique?: boolean;
  default?: unknown;
  description?: string;
  min?: number | string;
  max?: number | string;
  min_length?: number;
  max_length?: number;
  min_items?: number;
  max_items?: number;
  pattern?: string;
  enum?: string[];
  scale?: number;
  items?: { type: string; [k: string]: unknown };
  fields?: Field[];
  [k: string]: unknown;
}

export const EntitySchema = z.looseObject({
  name: z.string(),
  description: z.string().optional(),
  primary_key: z.array(z.string()).optional(),
  fields: z.array(FieldSchema),
});
export type Entity = z.infer<typeof EntitySchema>;

export const RelationshipSchema = z.looseObject({
  relationship_id: z.string(),
  parent: z.string(),
  child: z.string(),
  parent_key: z.array(z.string()).optional(),
  child_key: z.array(z.string()).optional(),
  cardinality: z.string(),
  optional_parent: z.boolean().optional(),
  description: z.string().optional(),
});
export type Relationship = z.infer<typeof RelationshipSchema>;

export const RuleSchema = z.looseObject({
  rule_id: z.string(),
  entity: z.string(),
  type: z.string(),
  description: z.string().optional(),
});
export type Rule = z.infer<typeof RuleSchema>;

export const CanonicalSchemaZ = z.looseObject({
  canonical_version: z.string().optional(),
  schema_id: z.string(),
  schema_version: z.string().optional(),
  title: z.string().optional(),
  description: z.string().optional(),
  entities: z.array(EntitySchema),
  relationships: z.array(RelationshipSchema).default([]),
  rules: z.array(RuleSchema).default([]),
});
export type CanonicalSchema = z.infer<typeof CanonicalSchemaZ>;

/** Defect catalog and profiles. */
export const DefectClass = z.enum(['bad', 'anomaly', 'boundary_valid']);
export const DefectSpecZ = z.looseObject({
  defect_id: z.string(),
  name: z.string(),
  class: DefectClass,
  compatible_types: z.unknown().optional(),
  targeting: z.string().optional(),
  parameters: z.record(z.string(), z.unknown()).optional(),
  description: z.string().optional(),
  example: z.string().optional(),
  expected_check: z.string().optional(),
  expected_outcome: z.string().optional(),
});
export type DefectSpec = z.infer<typeof DefectSpecZ>;
export const CatalogZ = z.looseObject({ catalog_version: z.string(), defects: z.array(DefectSpecZ) });
export type Catalog = z.infer<typeof CatalogZ>;

export const ProfileZ = z.looseObject({
  profile_id: z.string(),
  title: z.string().optional(),
  purpose: z.string().optional(),
  quality_mix: z.looseObject({
    bad_pct: z.union([z.number(), z.string()]).optional(),
    anomaly_pct: z.union([z.number(), z.string()]).optional(),
    boundary_valid_pct: z.union([z.number(), z.string()]).optional(),
  }).optional(),
  suggested_defects: z.array(z.looseObject({ defect_id: z.string(), weight: z.union([z.number(), z.string()]).optional() })).optional(),
  notes: z.string().optional(),
});
export type Profile = z.infer<typeof ProfileZ>;

/** Quality report (loose: later keys vary per mode). */
export const QualityReportZ = z.looseObject({
  pack_id: z.string().optional(),
  config_id: z.string().optional(),
  schema_id: z.string().optional(),
  seed: z.union([z.number(), z.string()]).optional(),
  profile: z.string().optional(),
  generated_at: z.string().optional(),
  summary: z.looseObject({
    status: z.string(),
    total_records: z.number(),
    valid_records: z.number(),
    validity_rate: z.number(),
    ledger_entries: z.number(),
    deliberate_failures_expected: z.number(),
    checks_failed_or_flagged: z.number(),
    missed_defects: z.number(),
    unexplained_findings: z.number(),
  }),
  volume: z.array(z.looseObject({ entity: z.string(), requested: z.union([z.number(), z.string()]), generated: z.number() })).default([]),
  quality_mix: z.array(z.looseObject({ entity: z.string(), records: z.number() })).default([]),
  defects_by_type: z.array(z.looseObject({ defect_id: z.string(), requested_rows: z.number(), injected_rows: z.number(), detected_rows: z.number() })).default([]),
  checks: z.array(z.looseObject({ entity: z.string(), check: z.string(), class: z.string(), expected: z.number(), actual: z.number(), match: z.boolean() })).default([]),
  referential_integrity: z.array(z.looseObject({ relationship_id: z.string(), parent: z.string(), child: z.string(), cardinality: z.string(), violations_expected: z.number(), violations_found: z.number() })).default([]),
  rule_conformance: z.array(z.looseObject({ rule_id: z.string(), entity: z.string(), description: z.string().optional(), violations_expected: z.number(), violations_found: z.number() })).default([]),
  batch_findings: z.array(z.looseObject({ check: z.string(), ref: z.string(), class: z.string(), detail: z.string() })).optional(),
  reproducibility: z.looseObject({ seed: z.union([z.number(), z.string()]).optional(), rerun_rule: z.string().optional() }).optional(),
  missed_defects: z.array(z.unknown()).default([]),
  unexplained_findings: z.array(z.unknown()).default([]),
});
export type QualityReport = z.infer<typeof QualityReportZ>;

export const ManifestZ = z.looseObject({
  pack_id: z.string().optional(),
  config_id: z.string().optional(),
  seed: z.union([z.number(), z.string()]).optional(),
  profile: z.string().optional(),
  generated_at: z.string().optional(),
  record_counts: z.record(z.string(), z.number()).optional(),
  results: z.unknown().optional(),
  outputs: z.array(z.looseObject({
    file_id: z.string(), path: z.string(), format: z.string().optional(),
    entity: z.string().nullish(), records: z.number().nullish(),
    bytes: z.number().nullish(), sha256: z.string().nullish(),
  })).default([]),
});
export type Manifest = z.infer<typeof ManifestZ>;

export interface LedgerRow {
  ledger_id: string;
  config_rule_id: string;
  case_class: 'bad' | 'anomaly' | 'boundary_valid' | string;
  defect_id: string;
  entity: string;
  record_ref: string;
  record_position: string;
  field: string;
  original_value: string;
  injected_value: string;
  expected_check: string;
  notes: string;
}
