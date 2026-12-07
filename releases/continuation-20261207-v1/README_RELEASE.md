# AMNAI continuation release — 20261207-v1

Release date: **7 December 2026 (Asia/Riyadh)**. Target: **Hostinger VPS8, instance 1772800, host `srv1772800`**.

This release connects the existing pinned paired-contour Acb computation to an HTTPS console, publishes selected earlier scientific records with their evidence boundaries, adds eight portal cards, and runs a bounded public-route audit. Deployment and acceptance results below were recorded on VPS8; local fixture tests are separate.

## Deployment and acceptance

| Component | Recorded status and scope | Public entry point |
|---|---|---|
| Research console 1.0.0 | **DEPLOYED / EXECUTED / VERIFIED**: five native HTTPS cases, real Acb subprocesses, stored receipts and deterministic replay | [Console](https://amnai.org/research/console/) |
| Scientific evidence publication | **DEPLOYED / VERIFIED**: 12 files matched their local bytes over certificate-verified HTTPS; all 16 static/routing checks passed, exit code 0 | [Evidence index](https://amnai.org/research/evidence/) |
| Portal integration | **DEPLOYED / VERIFIED**: eight new cards, 20 cards overall; five groups | [Site portal](https://amnai.org/site-portal/) |
| Site fabric 1.0.1 | **DEPLOYED / EXECUTED / VERIFIED** for the completed bounded HTTP audit below; functional checks remain `NOT_RUN` | [Route graph](https://amnai.org/site-fabric/), [JSON](https://amnai.org/site-fabric/graph.json) |
| Existing Imtithal blog 1.0.0 | Existing publisher retained; `check --expect-count 5` passed: 12 files, five published articles and five queued | [Blog](https://amnai.org/imtithal/blog/) |

The acceptance patch was applied to **12 deployed file targets**. The resulting source bundle manifest contains **20 files**. The alternative local five-article blog draft was not deployed or merged into the existing publication.

## Server layout

| Purpose | Server path |
|---|---|
| Release bundle and installer | `/opt/amnai/continuation-bundle/` and `install_release.py` |
| Console release / current link | `/srv/amnai-research-console/releases/20261207-v1/` and `/srv/amnai-research-console/current` |
| Pinned computation / Python | `/srv/amnai-research-console/engine/paired_contour_acb.py` and `/srv/amnai-research-console/engine/python/bin/python` |
| Console configuration / receipts | `/etc/amnai-research-console.json` and `/var/lib/amnai-research-console/` |
| Published scientific files | `/srv/amnai-research-evidence/20261207-v1/` |
| Route auditor / output | `/srv/amnai-site-fabric/` and `/var/lib/amnai-site-fabric/public/` |
| Portal source | `/srv/amnai-page-directory-20261204-v3/site-portal/index.html` |
| Existing blog | `/opt/amnai/imtithal-blog/`; `public` points to `releases/f138c284-5fe0-41f0-8067-4920ceb4c158` |
| Release receipts and original configuration backups | `/var/lib/amnai-continuation-20261207/` |
| Existing Nginx site / scoped include | `/etc/nginx/sites-enabled/amnai-network.conf` and `/etc/nginx/snippets/amnai-continuation-20261207.conf` |

The console listens only on `127.0.0.1:18949`; the existing Nginx HTTPS site exposes `/research/console/`. `amnai-research-console.service` uses `DynamicUser` and its state directory. The copied engine preserves the pinned source bytes and the original archived source path in receipts.

## Evidence and identifiers

| Artifact | SHA-256 |
|---|---|
| Original compressed payload, 39,608 bytes, after Base64 decoding | `f8d07629ad359e4933696843357e331f03ff63e845e9e3c142cbaf65d40f7c6f` |
| Compressed acceptance patch, 6,532 bytes | `02776e92dc93abb886e8bbeb809ec714a280bd4a1c258260f8cb0640967d4535` |
| Updated 20-file bundle manifest | `c2b23cb6212281cfb42f7a4b995a918150b4239850bfb83a1c07fe34a371dc04` |
| Native HTTPS verification, five cases | `a457997074d36bd97543f2d36edf45828c1d6d4eb3cde63df9240878357810d0` |
| Static HTTPS verification, 12 files / 16 checks | `6dfe99ae9b6f70375b1f5522db05ed9d25dd6d90a5fef5a4536c8c419db85da9` |
| Pinned paired-contour source | `30f177ff3df43eb70c472c2c03b53009c6230b58b085cb05b1c08e696253ca33` |

The original computation source is `/opt/amnai/ci-audits/paired-complex-centers-20261207/project/paired_contour_acb.py`, revision `dadff7f810054cf9a2e70cfc9aeea2706c9ffa24`. The native report is `/var/lib/amnai-continuation-20261207/console-verification/verification.json`.

Public scientific records: [publication manifest](https://amnai.org/research/evidence/manifest.json), [microjet receipt](https://amnai.org/research/evidence/microjet/receipt.json), [cases CSV](https://amnai.org/research/evidence/microjet/cases.csv), [decisions CSV](https://amnai.org/research/evidence/microjet/decisions.csv), [Arb result](https://amnai.org/research/evidence/li-tail/arb-result.json), [Arb receipt](https://amnai.org/research/evidence/li-tail/arb-receipt.json), and [linked Lean receipt](https://amnai.org/research/evidence/li-tail/lean-receipt.json).

Public release reports are **PUBLISHED / BYTE-VERIFIED**: [deployment acceptance](https://amnai.org/research/evidence/deployment.json), [native console verification](https://amnai.org/research/evidence/console-verification.json), [static verification](https://amnai.org/research/evidence/static-verification.json), and the [frozen accepted site-fabric graph](https://amnai.org/research/evidence/site-fabric-acceptance.json). The artifact hashes above identify the verification bytes; the deployment report also records later source metadata.

## Site-fabric audit and timer

Completed v1.0.1 run: **`route_20261207T111627_e7f35423c242`**. Recorded graph SHA-256: **`669cfb5536fb563695089935f96d598196a5c2b95f6c3414208cdb6d4d2eae11`**. `/site-fabric/graph.json` is a mutable latest-result endpoint; later timer runs can replace these bytes.

| Measure | Recorded result |
|---|---:|
| Configured location occurrences / unique configured nodes | 476 / 466 |
| Additional observed link nodes / all nodes | 512 / 978 |
| HTTP GET requests | 390 |
| HTTP OK / redirects / protected | 276 / 97 / 6 |
| Not found / HTTP errors | 9 / 2, both HTTP 405 |
| `NOT_PROBED` | 588 |
| Configured nodes probed | 208 / 466 = 44.635% |
| Functional checks | `NOT_RUN` for all 978 nodes |

Excluded configured routes remain in the coverage denominator. `configuration_discovery_complete=true`, `source_notes=[]`, and neither `REQUEST_COUNT_LIMIT` nor `TOTAL_BODY_LIMIT` occurred in this run. These values describe configuration discovery and bounded HTTP access, not application computation or authenticated access.

The default and hard request cap is **600 per run**, shared by configured paths and discovered links. Other limits remain four workers, 8-second socket timeout, 2 MiB per response, 32 MiB retained bodies, 2,000 graph nodes, one link-following level and a 30-minute service timeout. API/action/authentication routes remain excluded. Only one outside-prefix include is allowed, by exact path and SHA-256: `/opt/amnai-kernels-panel/1.0.0/panel-location.conf`.

`amnai-site-fabric.timer` is **installed, enabled and active**. The immediate cycle published `route_20261207T111808_ad6a124f5426`; the observed next trigger was **2026-12-07 17:17:30 UTC (20:17:30 Asia/Riyadh)**. The unit specifies `OnUnitActiveSec=6h`, `OnBootSec=3min`, `RandomizedDelaySec=2min` and `Persistent=true`. The accepted snapshot above remains available as a frozen artifact even as the latest graph changes.

## Commands and verification contract

Initial deployment entry point was `python3 -B /opt/amnai/continuation-bundle/install_release.py`. It checks the target hostname, source pin and bundle hashes, and refuses an existing release or duplicate portal section. It is not an in-place update command; the acceptance patch was applied separately.

The acceptance entry points below require fresh output paths. The native suite checks a single pole, an empty contour, a coalesced pole, exact pole contact rejection, and deterministic replay. It binds request IDs, inputs, source, stdout, result and downloaded receipt bytes; independent rational bounds for pi check the numerical intervals.

```sh
python3 -B /srv/amnai-research-console/current/verify_live.py \
  --base https://amnai.org/research/console/ \
  --expected-source-sha256 30f177ff3df43eb70c472c2c03b53009c6230b58b085cb05b1c08e696253ca33 \
  --out /var/lib/amnai-continuation-20261207/console-verification-repeat

python3 -B /opt/amnai/continuation-bundle/publish-support/verify_static_evidence.py \
  --portal-url https://amnai.org/site-portal/ \
  --out /var/lib/amnai-continuation-20261207/static-verification-repeat.json

systemctl status amnai-research-console.service amnai-site-fabric.service amnai-site-fabric.timer
systemctl list-timers --all amnai-site-fabric.timer
```

The route service runs `/usr/bin/python3 -B /srv/amnai-site-fabric/run.py --config /etc/nginx/sites-enabled/amnai-network.conf --out /var/lib/amnai-site-fabric/public`. Its file lock prevents overlapping writers. Static verification checks bytes, routes, MIME/CSP and portal links; it does not rerun the scientific experiments.

## Known fixes and remaining boundaries

- **Nginx index routing:** exact `/site-fabric/` uses the directory alias `/var/lib/amnai-site-fabric/public/`, `index index.html` and `autoindex off`; exact `/site-fabric/index.html` serves the file. The JSON route remains exact. The fallback `location /site-fabric/ { return 404; }` keeps raw `history/blobs` unavailable over HTTPS.
- **Portal group marker:** the installer replaces `<small>01 — 04</small>` with `<small>01 — 05</small>` only when the old marker occurs once. The new group contains eight cards; there is no stale total-12 label in the inspected live portal.
- **Microjet:** the published earlier `fixed-adaptive-sweep-r2` run contains **864 computed rows and 36 decision cells** for the 16/64-nozzle comparison. Publication rechecked stored bytes; it did not rerun the simulation. The model is not a physical thrust or perovskite–silicon measurement. [Scope and evidence](https://amnai.org/research/evidence/microjet/).
- **Li / Lean:** earlier results cover **four orders: 1, 2, 4 and 8**, using 2,000 positive zeros and cutoff `H=2516`. Publication linked existing Arb and Lean receipts; it did not rerun either. The Lean result remains conditional on its recorded counting, reflection, cutoff and directed-numerical premises. The main bound does not assume global RH; the optional simplified tail column does. **RH is not proved.** [Scope and exact records](https://amnai.org/research/evidence/li-tail/).
- **Blog schedule:** the existing five published plus five queued articles remain the publication source. Weekly production of five articles, requested for Saturday around 09:00 Asia/Riyadh, is **BLOCKED** by `too_many_active_automations` at **20/20**. State: `/opt/amnai/imtithal-blog/state/editorial-automation.json`. No duplicate automation or parallel blog was created.
- **Scope:** this release verifies the named components and checks. Existing linked service pages retain their own execution, authentication and evidence requirements; HTTP availability alone does not establish their functional completion.

## Current source artifact

The current `bundle.json.xz.b64` is a repack of the **final 20 source files plus their manifest**, after the deployed acceptance fixes. Decode Base64 and require SHA-256 `292f08087abc4d577879a3e8f39d8d061fd1bf8b92ab49250e1ecfd5153cc804` (42920 compressed bytes) before extracting its JSON path-to-text mapping. The original transport artifact remains in the initial commit; its historical hash is retained above. `acceptance-patch.json.xz.b64` preserves the exact locally generated correction payload used on VPS8. Do not rerun the installer over the existing release: it intentionally refuses collisions. No GitHub Actions or merge result is implied by the server acceptance.
