Use synthetic fixtures only. Add a failing example for a missed error and a passing example for its valid counterpart. Keep v1 compatible or document a new version.

Run `python -m unittest -v test_auditor`, `ruff check --extend-select I .` and `ruff format --check .` (Ruff 0.17.8). Include the expected exit codes in the PR.
