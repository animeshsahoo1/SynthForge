# Config management (requirement 16)

`synthforge.store.cli.ConfigStore(root)` (the file-based store used by the command line; the web server uses `synthforge.store.ConfigStore`, one folder per config) keeps configs as files: `<root>/<config_id>/v<N>.json`, the schema each version was saved with (`v<N>.schema.json`), and `index.json` (sha256, note, lineage).

| Need | How |
|---|---|
| Save | `store.save(config, schema, note)` returns the version. Saving the same content again keeps the version. The config must be valid, and the config and schema must pass the privacy gate. |
| Version | `versions(id)`, `get(id, v)`, `schema(id, v)`; `config_version` is set to the version number. |
| Clone | `clone(id, new_id, version, changes={"seed": 5, "volume.members": 10})` gives v1 with `cloned_from`. |
| Diff | `diff((id, 1), (id, 2))`: every changed, added or removed path; defect rules are matched by `id`. |
| Share as files | `export(id, v)` gives one JSON file with the config and its schema; `import_file(text)` stores it (a bare config also works). |
| Rerun | `rerun(id, out_dir, version)` gives an identical pack (same fingerprint and hashes). `rerun(..., changes={"seed": 7})` is an intentional variation, saved as a new version with `derived_from`, then run. |

Command line: `python -m synthforge.store.cli [--root configs] list | versions ID | show ID [-v N] | save config.json [--schema s.json] [--note T] | clone ID NEW | diff ID[@N] ID[@N] | export ID OUT.json | import FILE.json | rerun ID OUT_DIR [-v N] [--seed S]`.
