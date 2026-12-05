"""Output pack (module 3): the organisers' sample-pack layout, manifest, hashes, ZIP.

<pack>/
  input/generation_config.json      config as used (copied, so the pack can be rerun)
  input/schema.canonical.json       schema as used
  output/data/<format>/<entity>.<ext>   (SQL: output/data/sql/<schema_id>.sql)
  output/anomaly_ledger.csv
  output/manifest.json              results = null until module 4's validator fills it
  SYNTHETIC_DATA_NOTICE.md
"""

from .layout import PackLayout
from .ledger import LEDGER_COLUMNS, write_ledger
from .manifest import build_manifest, expected_quality, fingerprint, write_manifest
from .zipper import write_zip

__all__ = ["PackLayout", "LEDGER_COLUMNS", "write_ledger", "build_manifest", "expected_quality", "fingerprint",
           "write_manifest", "write_zip"]
