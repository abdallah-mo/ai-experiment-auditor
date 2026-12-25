# AI Experiment Auditor

[![Evidence checks](https://github.com/abdallah-mo/ai-experiment-auditor/actions/workflows/ci.yml/badge.svg)](https://github.com/abdallah-mo/ai-experiment-auditor/actions/workflows/ci.yml)

Catch mixed-up experiment folders before handing results to a teammate. This offline CLI compares the configuration and metrics against an expected run, checks file hashes, and reports missing evidence. Python 3.11–3.13, standard library only.

## Try a synthetic handoff

From the repository root:

```sh
python auditor.py examples/valid.json --expect-run demo-01 --require mae
python auditor.py examples/invalid.json --format markdown
python -m unittest -v test_auditor
```

The first command prints JSON with `valid: true` and two verified checksums. The second intentionally exits 1: a stale config hash, metrics from another run and missing RMSE. All demo numbers are fixtures. Redirect stdout to save a report; exit 0 means pass, 1 invalid evidence and 2 incorrect CLI usage.

```mermaid
flowchart LR
  M[Manifest v1] --> V[Identity and metadata]
  V --> H[Local path and SHA-256 checks]
  H --> C[Compare config seed and metric values with requirements]
  C --> R[JSON or Markdown plus exit code]
```

## [Manifest schema v1](examples/valid.json)

Place the manifest beside `config.json` and `metrics.json`. Use UTF-8 objects with unique keys, each at most 1 MiB. Extra metadata is ignored.

| Required key | Contract |
| --- | --- |
| `version`, `run_id` | Integer `1` and identifier matching `[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}` |
| `dataset`, `revision`, `seed` | Nonblank dataset version and code reference, nonnegative integer seed |
| `required_metrics` | Nonempty array of unique identifiers; repeat `--require` to enforce extra names independently |
| `files` | Object mapping relative paths to lowercase SHA-256 hex of exact bytes. Include both required files and any additional artifacts. Use `/` and identifier components without trailing dots. |

Both JSON artifacts repeat `run_id`. Config repeats `seed`; metrics has one finite number per required name at the top level. `files[n]` uses zero-based sorted path order. Generate digests after the final write with `hashlib.file_digest` as in [auditor.py](auditor.py). Keep the expected run ID and trusted manifest in version control.

Use stable local files from a trusted producer. This tool reads declared files, skips parsing mismatched evidence and never loads models. It cannot authenticate the manifest, detect undeclared omissions, prove metric correctness, prevent concurrent file replacement or establish reproducible training. Review identifiers before sharing reports.

[Contributing](CONTRIBUTING.md) · [MIT](LICENSE)
