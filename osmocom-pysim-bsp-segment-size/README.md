# pySim: encrypted BSP segments are 1036 bytes long, the limit is 1020

Target: https://gitea.osmocom.org/sim-card/pysim.git (`master`)
Checked on: master `39c2f6f` and `8abb944`, hampushellsberg-dev/pysim `3322531`
Affected: `pySim/esim/bsp.py`, `BspInstance.__init__`, `encrypt_and_mac`, `encrypt_and_mac_one`

## What happens

SGP.22 v3.1 section 2.5.3 (Protected Profile Package) splits the profile into
segments "of a maximum size of 1020 bytes (including the tag, length field and
MAC)", and an eUICC has to support segments "of at least up to this size". The
NOTE of the same section does the arithmetic for AES-CBC-128 with AES-CMAC-128:
1 byte tag, 3 bytes length and 8 bytes MAC leave 1008 bytes, and with the '80'
padding "each data segment can only contain 1007 bytes of the PPP data block".

pySim computes one size for both kinds of segment:

```python
        TAG_LEN = 1
        length_len = len(bertlv_encode_len(MAX_SEGMENT_SIZE))
        self.max_payload_size = MAX_SEGMENT_SIZE - TAG_LEN - length_len - self.m_algo.l_mac
```

That is 1008, which is right for a MAC-only segment ('88'). `encrypt_and_mac()`
cuts the plaintext at the same 1008 bytes. 1008 is a multiple of the block
size, so the padding ('80', then zeroes up to the block boundary) adds a whole
block: 1024 bytes of ciphertext, 8 bytes of MAC and the 4-byte header make a
segment of 1036 bytes. Every full '86' segment of a profile over 1007 bytes
comes out that way, from `ProtectedProfilePackage.from_upp()` and so from
`BoundProfilePackage.encode()` and osmo-smdpp.

An eUICC that accepts longer segments installs such a package. One that holds
to the limit does not: a card answered the first '86' segment of a Bound
Profile Package built this way with a ProfileInstallationResult carrying
bppCommandId loadProfileElements(5) and errorReason bspStructureError(7),
while the same profile installed on another card. With the plaintext cut at 1007 bytes the same
card took every segment of the same profile (eight of 1020 bytes and a short one).

## Repro

`repro_bsp_segment_size.py` protects a 5000-byte block both ways and prints the
segment lengths:

```
3322531:         encrypted '86' segments: [1036, 1036, 1036, 1036, 988]   -> FAIL (exit 1)
with the patch:  encrypted '86' segments: [1020, 1020, 1020, 1020, 988]   -> PASS (exit 0)
both:            MAC-only  '88' segments: [1020, 1020, 1020, 1020, 980]
```

## Fix

`pysim-bsp-segment-size.patch`, commit `4731bf7` on master `8abb944` (Change-Id
`Ie59a8fb3d6cefc079e4e065d8ab9bd9cec886513`, for Gerrit; the same change as `7bbb22e` on
hampushellsberg-dev/pysim `3322531`, `esim.bsp: keep encrypted segments within 1020 bytes`): a second
attribute, `max_encrypted_payload_size`, is the largest plaintext whose padded
ciphertext fits the 1008 bytes (1007 for a 16-byte block). `encrypt_and_mac()`
cuts at it and `encrypt_and_mac_one()` asserts it. `max_payload_size` and the
MAC-only path are unchanged, and the receiving side reads segments of either
length as before. `TestBSPsegmentSize` in `tests/unittests/test_esim_bsp.py`
checks the segment lengths around the boundary, the round trip, and the MAC-only
segments; two of its three tests fail without the fix.

## YggdraSIM side

Until the pin moves to a pySim with the fix, `install_encrypted_segment_limit`
(`SCP11/shared/bsp_segment_limit.py`) replaces `BspInstance.encrypt_and_mac` of
a pySim that does not declare `max_encrypted_payload_size` with one that cuts at
1007 bytes; it leaves a pySim that declares it alone. `check_segment_sizes` in
the same module reads every Bound Profile Package the Local SM-DP+ builds and
refuses one with a segment above 1020 bytes (`BspSegmentTooLong`), so the
compensation states its effect. The simulated eUICC's own copy of the BSP
(`SIMCARD/bsp.py`) had the same formula and was fixed with it.
`tests/test_bsp_segment_limit.py` and the whole-load tests on a scripted eUICC
that takes no segment above 1020 bytes (`tests/test_scp11_local_access.py`) pin it.

After the pin move: delete `install_encrypted_segment_limit` and its call, keep
`check_segment_sizes`.

## Stress-test checklist

- [x] Plaintext of 1, 1006, 1007, 1008, 1009, 2014, 2015 and 5000 bytes: no
      encrypted segment above 1020 bytes, the count is ceil(n / 1007), and the
      segments decrypt to the input.
- [x] A 1007-byte plaintext gives one segment of exactly 1020 bytes.
- [x] MAC-only segments still carry 1008 bytes (1020 with header and MAC).
- [x] A package cut at 1008 bytes by another SM-DP+ still decrypts
      (`TestBSPdecode` is unchanged and passes).
- [x] No other `tests/unittests` result changes.
- [x] A load on the card that refused the 1036-byte segment: all segments accepted.

## Validation

`validation.txt`: the repro on `3322531` and on the fix commit; the
`tests/unittests` summary before and after; since 2026-11-20 the same on master `8abb944`
and `4731bf7`, with pySim's CI jobs.
