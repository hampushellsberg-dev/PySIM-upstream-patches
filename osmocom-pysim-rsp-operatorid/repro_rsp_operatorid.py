# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 1oT OÜ. Authored by Hampus Hellsberg.

"""Minimal repro: the SGP.32 v1.3 module does not compile against pySim's RSPDefinitions.

The SGP.32 v1.3 ASN.1 module imports OperatorId and VendorSpecificExtension
FROM RSPDefinitions (sgp22v2). SGP.22 v3.1 Annex H names the first OperatorId
(page 438) and defines the second (page 439, #SupportedFromV2.4.0#); pySim's
v2 module calls the first OperatorID and lacks the second, so asn1tools
refuses the imports. Exits 1 while it does, 0 once the patch adds both names.

    python repro_rsp_operatorid.py [path/to/SGP.32-v1.3.asn1]

With the optional path the published SGP.32 v1.3 module is compiled against
pySim's RSPDefinitions as well.
"""

from __future__ import annotations

import re
import sys
from importlib import resources

import asn1tools
import pySim

IMPORTER = """Importer DEFINITIONS AUTOMATIC TAGS ::= BEGIN
IMPORTS OperatorId, VendorSpecificExtension FROM RSPDefinitions {joint-iso-itu-t(2) international-organizations(23) gsma(146) rsp(1) asn1modules(1) sgp22v2(2)};
Owner ::= SEQUENCE { profileOwner [23] OperatorId }
VendorInfo ::= SEQUENCE { info [10] VendorSpecificExtension }
END
"""
MISSING = re.compile(r"Type '([\w-]+)' imported by module '[\w-]+' not found in module 'RSPDefinitions'")


def rsp_text() -> str:
    directory = resources.files("pySim.esim").joinpath("asn1").joinpath("rsp")
    return "\n".join(entry.read_text(encoding="utf-8") for entry in directory.iterdir() if entry.name.endswith(".asn"))


def try_compile(label: str, text: str) -> str | None:
    """None when it compiles, else the first name RSPDefinitions lacks (or the error)."""
    try:
        spec = asn1tools.compile_string(text, codec="der")
    except asn1tools.CompileError as error:
        print(f"  FAIL {label}: CompileError: {error}")
        found = MISSING.search(str(error))
        return found.group(1) if found else str(error)
    print(f"  OK   {label}: modules {sorted(spec.modules)}")
    return None


def main() -> int:
    print(f"pySim from {pySim.__file__}")
    base = rsp_text()
    missing = [try_compile("minimal importer of OperatorId and VendorSpecificExtension", base + "\n" + IMPORTER)]
    if len(sys.argv) > 1:
        with open(sys.argv[1], encoding="utf-8") as handle:
            missing.append(try_compile("SGP.32 v1.3 module", base + "\n" + handle.read()))
    missing = [name for name in missing if name is not None]
    print()
    if not missing:
        print("PASS: the names SGP.32 imports resolve in pySim's RSPDefinitions.")
        return 0
    print(f"FAIL: pySim's RSPDefinitions lacks {', '.join(dict.fromkeys(missing))}.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
