# pySim: the files after a DF created by a GFM PE land beside the DF, not in it

Target: https://gitea.osmocom.org/sim-card/pysim.git (`master`)
Checked on: master `cc5d16a`, hampushellsberg-dev/pysim `3322531`
Affected: `pySim/esim/saip/__init__.py`, `ProfileElementGFM.pe2files`

## What happens

TCA SAIP V3.4.1 section 8.3.5 (Generic File management PE, page 45): "Files are
always created within the current DF", the PE starts with the MF as current DF,
and of createFCP: "In case a DF/ADF is created it shall be automatically
selected. No EF shall be selected in this case." The files that follow a created
DF are therefore created in it until a `filePath` selects another DF.

`pe2files()` keeps one `path`, set only by `filePath`, and creates every file in
it. The node tree does select a created DF (`FsNodeDF.add_file` returns it as the
new current DF), but `perform()` calls `pe_sequence.cd(path)` with the stale path
before each file, so the selection is undone. A PE that creates a DF and its EFs
without a `filePath` in between, as several real profiles do, decodes with the
EFs at the level of the DF.

YggdraSIM's reference profile has two such PEs. On `3322531` the 28 EFs of
DF.GSM (7F20) and the six files of the PKCS#15 application (7F50) decode as
files of the MF; with the fix they are in 7F20 and 7F50. The 116 UPPs under
`smdpp-data/upp/` place every GFM file the same way before and after.

## Repro

`repro_saip_gfm_df_select.py`, run from a pySim tree, adds a GFM PE with DF 7F2F,
DF 5F01, EF 6F01 (no `filePath` between them), then `filePath` 7F2F and EF 6F02,
to the TS.48 UPP and lists where the files land:

```
3322531:   ['3F00/5F01', '3F00/6F01', '3F00/7F2F', '3F00/7F2F/6F02']                -> FAIL (exit 1)
the fix:   ['3F00/7F2F', '3F00/7F2F/5F01', '3F00/7F2F/5F01/6F01', '3F00/7F2F/6F02']  -> PASS (exit 0)
```

## Fix

`pysim-saip-gfm-df-select.patch`, commit `5d40846` on osmocom master `cc5d16a` for Gerrit
(Change-Id `I1895083980b87431738438035bd75d682d60da0e`); the same change is commit `8b5cde6` on
hampushellsberg-dev/pysim `3322531`:
`perform()` returns the current DF after the file it created, the path plus the
new file's FID for a DF or ADF (the MF itself for a PE that creates the MF), and
the createFCP branch takes it. A file with a `dfName` is created at MF level:
8.3.5 creates every file in the current DF "with the exception of ADFs", and the
Fcp comment of 8.3.2 has `dfName` apply only to ADFs. Without that, an ADF created
right after a DF would hang under the DF and a later `filePath` to its temporary
file ID would not find it (the first version of the commit, `19bf168`, failed so).
A `filePath` still overrides the selection. `test_gfm_created_df_is_selected` in
`tests/unittests/test_esim_saip.py` checks both cases and fails without the fix.

## YggdraSIM side

Running YggdraSIM's tests on the fix found a writer that leaned on the old
reading: `_gfm_transaction` in `Tools/ProfilePackage/saip_filesystem_mutation.py`
wrote one `filePath` per parent DF and then every child, so an EF listed after
a child DF was created inside that DF by a reader that follows 8.3.5
(`tests/test_saip_filesystem_mutation.py`, `missing=['3F00/7F99/6F10']`). It now
selects the parent again after each DF it creates, which reads the same before
and after the fix. YggdraSIM's tree walker (`_emit_gfm_filesystem_rows` in
`yggdrasim_common/gui_server/actions/saip.py`) followed the rule for an EF after
a created DF but not for a DF, and forgot the created DF at the next
FileManagement; it follows 8.3.5 throughout now, so the workbench's file tree,
its GFM card and pySim agree. No compensation is installed: what YggdraSIM
writes no longer depends on which reading pySim has, and the pin move brings
the decode. The materializer also refuses a DF with an AID now: `dfName` is
forbidden for Create DF (8.3.5, page 46), and such an Fcp reads as an ADF.

## Stress-test checklist

- [x] DF, DF, EF without `filePath`: nested two levels.
- [x] DF, then an ADF (`dfName`) without `filePath`: the ADF at MF level, found by a later `filePath`.
- [x] `filePath` after a created DF: the next file goes where it points.
- [x] The 116 UPPs under `smdpp-data/upp/`: GFM file placement unchanged.
- [x] YggdraSIM reference profile: DF.GSM and PKCS#15 files under their DFs.
- [x] `tests/unittests`: only the failures master has (`test_log` colour codes,
      `test_smpp_ota_tool` without smpplib); pylint `--errors-only` as CI: clean.

## Validation

`validation.txt`.
