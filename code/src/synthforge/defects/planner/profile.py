"""Profiles as the organisers ship them. The custom profile is a template full of <placeholders>."""


def is_placeholder(value) -> bool:
    return isinstance(value, str) and value.strip().startswith("<") and value.strip().endswith(">")


def clean(profile: dict) -> dict:
    """The profile without template placeholders ("<0-100>", "<number>", "<any id from defect_catalog.json>").

    A placeholder is an unfilled blank, so it means "not set": a share is left out (the default applies), a suggested
    defect with no real id is dropped, and a placeholder weight or parameter is ignored.
    """
    profile = dict(profile or {})
    if isinstance(profile.get("quality_mix"), dict):
        profile["quality_mix"] = {k: v for k, v in profile["quality_mix"].items() if not is_placeholder(v)}
    suggestions = []
    for item in profile.get("suggested_defects", []):
        if not isinstance(item, dict) or not item.get("defect_id") or is_placeholder(item["defect_id"]):
            continue
        item = {k: v for k, v in item.items() if not is_placeholder(v)}
        if isinstance(item.get("params"), dict):
            item["params"] = {k: v for k, v in item["params"].items() if not is_placeholder(v)}
        suggestions.append(item)
    if "suggested_defects" in profile:
        profile["suggested_defects"] = suggestions
    return profile
