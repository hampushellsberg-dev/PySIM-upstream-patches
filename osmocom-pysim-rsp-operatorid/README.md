# pySim RSP schema: two names the SGP.32 module imports are missing

The SGP.32 v1.3 ASN.1 module imports 37 names from the SGP.22 module:

```
IMPORTS ... VendorSpecificExtension, DpProprietaryData, OperatorId, ...
    FROM RSPDefinitions {... asn1modules(1) sgp22v2(2)};
```

`pySim/esim/asn1/rsp/rsp.asn` has 35 of them. It declares the profile owner type
as `OperatorID`, where SGP.22 v3.1 Annex H (page 438) and SGP.32 spell it
`OperatorId`, and it has no `VendorSpecificExtension`, which Annex H defines on
page 439 and marks `#SupportedFromV2.4.0#`.

## What goes wrong

Compiling the published SGP.32 v1.3 module together with pySim's RSP module --
the only way to decode SGP.32 types that reference SGP.22 ones -- fails:

```
FAIL SGP.32 v1.3 module: CompileError: Type 'OperatorId' imported by module
'SGP32Definitions' not found in module 'RSPDefinitions'.
```

and, with the name alone added, on the next import:

```
FAIL SGP.32 v1.3 module: CompileError: Type 'VendorSpecificExtension' imported
by module 'SGP32Definitions' not found in module 'RSPDefinitions'.
```

Until 2026-10-30 the second one was hidden: patch set 1 of the
StoreMetadataRequest change (Gerrit 43977, `osmocom-pysim-rsp-v3-metadata/`)
brought `VendorSpecificExtension` along, and review dropped that change.

Every tool that wants SGP.32 decoding on top of pySim has to patch the names in
first. YggdraSIM did (`_supplement_operator_id` in
`Tools/Asn1TlvDecode/gsma_schema.py`, retired on 2026-10-30), and placing that
declaration was itself the cause of a defect: inserted before the last `END`
of pySim's `asn1/rsp` files, it landed in a PKIX module whenever the file
system listed `rsp.asn` first.

## Repro

```
python repro_rsp_operatorid.py [path/to/SGP.32-v1.3.asn1]
```

Compiles a minimal module that imports both names from `RSPDefinitions`, and
with the optional path the SGP.32 v1.3 module too, and names what is missing.
Exits 1 against an unpatched pySim, 0 with the patch.

## The patch

`pysim-rsp-operatorid.patch` (after `pysim-rsp-v3-module.patch`; it extends that
patch's test file) adds to the v2 module

```asn1
OperatorId ::= OperatorID

VendorSpecificExtension ::= SEQUENCE OF SEQUENCE { -- #SupportedFromV2.4.0#
    vendorOid [0] OBJECT IDENTIFIER,
    vendorSpecificData [1] ANY
}
```

`OperatorId` is an alias rather than a rename: `ProfileInfo`,
`StoreMetadataRequest` and `ProfilePolicyAuthorisationRule` keep referencing
`OperatorID`, both names encode the same, and nothing that encodes or decodes by
either name changes. Annex H types the two members of `VendorSpecificExtension`
as `OPENTYPE.&typeId` and `OPENTYPE.&Type`, which encode as OBJECT IDENTIFIER
and ANY -- the same substitution the v3.1 module (`rsp_v3`) makes. Tests: the
alias encodes like `OperatorID`; a module importing both names from
`RSPDefinitions` compiles and round-trips them; `VendorSpecificExtension`
encodes as in the v3.1 module.

Commit subject: `esim/asn1/rsp: add the two types the SGP.32 module imports` (Gerrit
44008 patch set 2, `f5db5a8`). Patch set 1 and the fork's `adf97af` add `OperatorId`
only, under the subject `esim/asn1/rsp: add OperatorId as an alias of OperatorID`.

## Validation

`validation.txt`: the repro before and after, the SGP.32 v1.3 module of the
specification library included (since 2026-11-20 also for Gerrit 44008 patch set 2, `f5db5a8` on
44007 patch set 2; patch set 1 added `OperatorId` only and sat on 44007 patch set 1); every `tests/unittests` file run the way
pySim's CI runs them and the CI pylint call at the commit.

## The YggdraSIM-side half

YggdraSIM pins hampushellsberg-dev/pysim, and `_supplement_operator_id` is gone:
`gsma_schema` compiles pySim's RSP files and the SGP.32 v1.3 module as they are,
and `test_sgp32_compiles_with_rsp_asn_first_or_last` in
`tests/test_asn1_context_decoder.py` compiles them in both file orders.

## Stress-test checklist

- [x] `OperatorId` and `OperatorID` encode and decode the same.
- [x] A module importing `OperatorId` and `VendorSpecificExtension` from `RSPDefinitions` compiles.
- [x] The published SGP.32 v1.3 module compiles against pySim's RSPDefinitions with no supplement, in either file order.
- [x] `VendorSpecificExtension` encodes the same in the v2 and the v3.1 module.
- [x] No other `tests/unittests` result changes.
