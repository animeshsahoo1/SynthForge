"""XML writer. One file per entity, rows streamed, 2-space indent, UTF-8, '\\n'.

  <?xml version="1.0" encoding="UTF-8"?>
  <dataset entity="orders" records="2">          (the organisers' P01 layout)
    <record>
      <order_id>O1</order_id>
      <ship>                                   nested object -> child elements
        <city>Springfield</city>
      </ship>
      <tags><item>A</item><item>B</item></tags> array -> one <item> per value
      <note nil="true"/>                        null
    </record>                                   missing field -> no element at all
  </dataset>

Like JSON, it keeps the record's own shape: fields in schema order, then any extra keys (planted
UNKNOWN_FIELD defects stay visible). Values are the same text as CSV (decimals at their own scale,
true/false, ISO dates, UTC timestamps with Z) and are never repaired. A key that is not a valid XML
name is written as <field name="...">. Characters XML cannot hold use the `_xHHHH_` escape (see xml_text).
The record count comes first, so records are spooled to a temporary file and then copied in.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable, Mapping

from .base import FileInfo, HashingSink, Spool
from .render import scalar_text
from .text_formats import _ordered_row
from .xml_text import is_xml_name, xml_text


def _tags(key: str) -> tuple[str, str]:
    if is_xml_name(key):
        return f"<{key}", f"</{key}>"
    return f'<field name="{xml_text(key, attribute=True)}"', "</field>"


def _element(key: str, value: Any, pad: str, out: list[str]) -> None:
    open_, close = _tags(key)
    if value is None:
        out.append(f'{pad}{open_} nil="true"/>')
    elif isinstance(value, Mapping):
        if not value:
            out.append(f"{pad}{open_}/>")
            return
        out.append(f"{pad}{open_}>")
        for k, v in value.items():
            _element(str(k), v, pad + "  ", out)
        out.append(f"{pad}{close}")
    elif isinstance(value, (list, tuple)):
        if not value:
            out.append(f"{pad}{open_}/>")
            return
        out.append(f"{pad}{open_}>")
        for item in value:
            _element("item", item, pad + "  ", out)
        out.append(f"{pad}{close}")
    else:
        out.append(f"{pad}{open_}>{xml_text(scalar_text(value))}{close}")


def write_xml(path: Path, entity: Mapping[str, Any], rows: Iterable[Mapping[str, Any]]) -> FileInfo:
    path = Path(path)
    order = [f["name"] for f in entity.get("fields", [])]
    name = entity["name"]
    spool = Spool(path, "records")
    try:
        for row in rows:
            out = ["  <record>"]
            for key, value in _ordered_row(row, order).items():
                _element(str(key), value, "    ", out)
            out.append("  </record>")
            spool.write("\n".join(out) + "\n")
            spool.count += 1
        with HashingSink(path) as sink:
            sink.write(f'<?xml version="1.0" encoding="UTF-8"?>\n'
                       f'<dataset entity="{xml_text(name, attribute=True)}" records="{spool.count}">\n')
            spool.copy_into(sink)
            sink.write("</dataset>\n")
            digest = sink.close()
    finally:
        spool.discard()
    return FileInfo(path=str(path), format="xml", entity=name, records=spool.count,
                    bytes=sink.bytes, sha256=digest)
