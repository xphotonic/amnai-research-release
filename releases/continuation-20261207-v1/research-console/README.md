# AMNAI research console 1.0.0

This adapter runs exactly one installed computation: the pinned paired-contour Acb CLI.
Local source preparation and local transport tests are not VPS8 deployment evidence.

## Fixed runtime contract

* Python: `/srv/amnai-research-console/engine/python/bin/python`.
* Source: `/srv/amnai-research-console/engine/paired_contour_acb.py`.
* The installer copies the existing Python environment and pinned source byte for byte into the public service's traversable runtime tree. Each receipt retains `/opt/amnai/ci-audits/paired-complex-centers-20261207/project/paired_contour_acb.py` as `source.original_path`; execution and source hash checks use the copied `source.path`.
* The administrative JSON has exactly `source_sha256`, optional `source_revision`, and optional `public_origin` (default `https://amnai.org`). Startup and each execution check the source hash. The supplied example pin was confirmed by the root agent's live source inspection; the administrator must recheck it during installation.
* Only `a`, `gamma`, `radius`, `center_re`, `center_im` and `bits` are accepted. Rational strings are at most 64 characters/212 bits; decimals and fractions are exact, scientific notation is excluded. Domain: a>=0, gamma/radius>0, integer precision 96..256.
* Loopback listener only. Maximum request body 4096 bytes, body-read timeout 10 seconds, child timeout 45 seconds, two computation slots, global bucket 24 requests/minute with burst 12. Minimum 128 MiB free storage before computation. No automatic deletion of evidence.
* Each request runs an independent subprocess, using an argv list and a minimal environment. No client file paths, commands, code, interpreter, imports, output directory or environment fields are accepted.
* `PASS`, `INCONCLUSIVE`, pole rejection, timeout, source mismatch and execution failure stay distinct. `INCONCLUSIVE` returns HTTP 200 with that explicit status. A pole-on-path rejection returns HTTP 422 and records zero evaluations.
* POST requires the exact configured HTTPS Origin; Fetch Metadata, when supplied, must say same-origin. Origin validation prevents browser cross-site invocation; this is a bounded public mathematical service, not a user authentication mechanism.

## Routes

The backend accepts preserved `/research/console/` prefixes or a reverse proxy that strips that prefix.

* `GET /research/console/`: Arabic mobile layout and existing-result catalog.
* `POST /research/console/api/contour`: fixed computation, fresh UUID and receipt.
* `GET /research/console/receipt/{uuid}`: exact stored receipt bytes. Its SHA-256 is in `X-Content-SHA256` and in the POST envelope. Receipt does not contain its own hash. Separate input, raw stdout, parsed result, source and receipt hashes retain their meaning.

## Installation handoff

Root owns the deployed code/config; DynamicUser reads them and writes only its persistent StateDirectory. Install the service file using the actual release location or create `/srv/amnai-research-console/current`. Its administrative config belongs at `/etc/amnai-research-console.json`. State is `/var/lib/amnai-research-console`. Verify that the dynamic service identity can traverse/read the copied source and execute the copied Python environment. Preserve the original archive permissions under `/opt/amnai`. The service never starts with a mismatched source pin.

`nginx-location.conf` is a location-only include for the existing HTTPS server. It preserves the prefix. Test the existing Nginx configuration before reload. It does not add or change certificates or other sites.

## Catalog contract

`catalog.json` is filled by the root deployment task from inspected existing evidence. Initially it contains an empty list. No placeholder numerical successes are supplied.

```json
{"schema":"amnai.research-catalog/1","updated_at":"2026-12-07T00:00:00Z","items":[{"title":"Title","description":"Scope and actual evidence date","status":"RECORDED_VERIFIED","url":"https://amnai.org/existing-route/","links":[{"label":"Evidence","url":"https://amnai.org/existing-evidence.json"}]}]}
```

The example above describes the format only. Replace it with actual observed paths and claims. The interface uses textContent and allows only HTTPS links; it does not run catalog content.

## Verification

`python3 test_local.py` tests validation, HTTP binding, exact receipt delivery, origin rejection, source mismatch and saturation using an explicitly labelled temporary transport fixture. It performs no VPS8 or Acb computation.

After deployment, run the REAL acceptance suite:

```sh
python3 verify_live.py --base https://amnai.org/research/console/ \
  --expected-source-sha256 30f177ff3df43eb70c472c2c03b53009c6230b58b085cb05b1c08e696253ca33 \
  --out /path/to/a/fresh/verification-directory
```

Five real HTTPS requests cover one pole (pi*i), an empty circle (0), a coalesced pole (2*pi*i), exact pole contact rejection, and deterministic replay. The checker derives independent exact rational pi bounds from Machin's formula, compares interval endpoints, requires real evaluation counts and the VPS8 hostname, checks exact request/source/stdout/result/receipt bindings, and downloads each unmodified receipt. It uses ordinary TLS certificate verification. The result is `verification.json` plus the five received receipts; only a successful real run establishes the deployed path.

This component does not run or claim new Li, Lean proof, microjet or physical sensor experiments. Existing results may be linked in the catalog with their own evidence boundaries.
