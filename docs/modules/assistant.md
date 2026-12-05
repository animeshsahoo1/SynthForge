# Schema assistant (rule based, no LLM)

`python -m synthforge.assistant schema.json` lists suggestions. `--apply S01,S04 --out new.json` (or `--apply all`) writes a changed copy. In Python: `synthforge.assistant.suggest(schema)` and `apply(schema, suggestions, ids)`.

It looks for:
- **keys:** a missing primary key, or a key column that is not required;
- **types:** strings that are emails, URLs, UUIDs, dates or timestamps; status-like strings that should be categories;
- **constraints:** country codes (any ISO code), missing `max_length`, a decimal without a scale, money without `min: 0`, counts without a minimum;
- **relationships:** a `*_id` field that matches another entity's key;
- **rules:** start/end pairs (`compare`), qty x price = total (`derived_product`), birth date before sign-up (`min_age`), a field that only has a value in one status (`status_dependent`);
- **privacy:** field names for personal or secret data (advice only, no patch).

Every suggestion is advice with a patch; nothing changes until it is applied. The same schema always gives the same list; new rule ids never collide with existing ones; applying a patch keeps the schema valid (tested on every sample schema). An optional LLM helper is out of scope here.
