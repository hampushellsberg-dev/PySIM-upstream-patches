# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (c) 2026 1oT OÜ. Authored by Hampus Hellsberg.

"""Repro: pySim places the files after a DF created by a GFM PE beside the DF, not in it.

Run from a pySim tree (it reads smdpp-data/upp/TS48v2_SAIP2.3_NoBERTLV.der) with that
tree first on PYTHONPATH. Exit 0 when the files land in the created DFs, 1 otherwise.
"""

from __future__ import annotations

import sys

import pySim
from osmocom.tlv import bertlv_parse_one
from osmocom.utils import h2b
from pySim.esim.saip import ProfileElementSequence, asn1

EXPECTED = ["3F00/7F2F", "3F00/7F2F/5F01", "3F00/7F2F/5F01/6F01", "3F00/7F2F/6F02"]


def fcp(fid: str, fd: str, **kwargs: bytes) -> tuple:
    return ("createFCP", dict(fileDescriptor=h2b(fd), fileID=h2b(fid),
                              securityAttributesReferenced=b"\x01", **kwargs))


def main() -> int:
    print(pySim.__file__)
    with open("smdpp-data/upp/TS48v2_SAIP2.3_NoBERTLV.der", "rb") as handle:
        der = handle.read()
    tlvs = []
    while der:
        _tag, _length, _value, rest = bertlv_parse_one(der)
        tlvs.append(der[: len(der) - len(rest)])
        der = rest
    # DF 7F2F, then DF 5F01 and EF 6F01 with no filePath between: per SAIP V3.4.1
    # 8.3.5 each created DF is selected, so 5F01 is in 7F2F and 6F01 in 5F01.
    cmds = [[fcp("7f2f", "7821", pinStatusTemplateDO=h2b("010a")),
             fcp("5f01", "7821", pinStatusTemplateDO=h2b("010a")),
             fcp("6f01", "4121", efFileSize=b"\x02"),
             ("filePath", h2b("7f2f")),
             fcp("6f02", "4121", efFileSize=b"\x02")]]
    gfm = asn1.encode("ProfileElement", ("genericFileManagement", {
        "gfm-header": {"mandated": None, "identification": 99}, "fileManagementCMD": cmds}))
    pes = ProfileElementSequence.from_der(b"".join(tlvs[:-1]) + gfm + tlvs[-1])
    got = sorted(pes.pe_list[-2].files.keys())
    print("files:   ", got)
    print("expected:", EXPECTED)
    if got != EXPECTED:
        print("FAIL: files after a created DF are not in it")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
