"""Text that is always valid inside XML 1.0, without losing any character.

XML 1.0 cannot hold most control characters (U+0000 to U+001F except tab, LF, CR), lone surrogates,
or U+FFFE / U+FFFF, even as character references. Such characters are written with the Office
escape `_xHHHH_` (what Excel itself does), and a literal `_xHHHH_` in the data is protected as
`_x005F_xHHHH_`, so a reader can always get the original value back. CR is written as `&#13;`
because XML parsers would otherwise turn it into LF.
"""

from __future__ import annotations

import re

_OFFICE_ESCAPE = re.compile(r"_(x[0-9A-Fa-f]{4}_)")
_ILLEGAL = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff￾￿]")
_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9._-]*$")


def xml_text(value: str, attribute: bool = False) -> str:
    text = _OFFICE_ESCAPE.sub(r"_x005F_\1", value)
    text = _ILLEGAL.sub(lambda m: f"_x{ord(m.group()):04X}_", text)
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\r", "&#13;")
    if attribute:
        text = text.replace('"', "&quot;").replace("\n", "&#10;").replace("\t", "&#9;")
    return text


def unescape_office(text: str) -> str:
    """Reverse of the `_xHHHH_` part of xml_text (for readers and tests)."""
    return re.sub(r"_x([0-9A-Fa-f]{4})_", lambda m: chr(int(m.group(1), 16)), text)


def is_xml_name(name: str) -> bool:
    """A safe element name: letters, digits, '.', '-', '_'; not starting with a digit or 'xml'."""
    return bool(_NAME.match(name)) and not name.lower().startswith("xml")
