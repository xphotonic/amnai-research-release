# AMNAI continuation release · 2026-12-07

This independent release contains the bounded Acb HTTPS console, a read-only site route auditor, scientific evidence publication helpers, and the VPS8 installer. It preserves the existing Imtithal blog and previous research artifacts.

## Acceptance boundary

Source preparation and local parser/transport checks are complete. VPS8 deployment and real HTTPS computation acceptance are pending at this commit. No physical measurement, new Lean proof, or proof of RH is claimed. Existing microjet and Li receipts are integrity-checked before publication.

## Installation artifact

`bundle.json.xz.b64` is the Base64 encoding of an XZ-compressed UTF-8 JSON mapping of file paths to source text. Decode it and verify SHA-256 `f8d07629ad359e4933696843357e331f03ff63e845e9e3c142cbaf65d40f7c6f` (39,608 bytes) before extracting into the documented staging directory. `bundle-manifest.json` pins each source file.

The installer is deliberately limited to srv1772800 and its existing source/evidence paths. Inspect existing state before running it; it does not blindly overwrite existing releases. The console acceptance command is documented in its README. Source code is included as ordinary files for review.
