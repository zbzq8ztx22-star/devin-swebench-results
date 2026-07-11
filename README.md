# Cognition SWE-bench Results

Cognition's public SWE-bench evaluation harness, agent prompts, and patch outputs.

**Methodology:** [SWE-bench technical report](https://cognition.ai/blog/swe-bench-technical-report)  
**Detailed harness docs:** [docs/HARNESS.md](docs/HARNESS.md)

This repository documents how Cognition adapted SWE-bench for **autonomous agents** (not assisted LLM file lists). It does **not** reproduce Devin scores — it publishes harness mechanics and result artifacts.

---

## Repository layout

| Path | Purpose |
|------|---------|
| `harness/` | Python package that generates agent setup scripts, eval scripts, and prompts per SWE-bench instance |
| `output_diffs/pass/` | Agent patches that passed grading |
| `output_diffs/fail/` | Agent patches that failed grading |
| `docs/HARNESS.md` | Step-by-step eval pipeline (git hygiene, patch ordering, grading) |
| `scripts/verify_harness.py` | Mock validator for harness invariants (no dataset download) |

---

## Quickstart

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Validate harness invariants on bundled mock instance (offline)
python scripts/verify_harness.py --mock

# Inspect generated scripts for a real instance (requires `datasets` + network)
python - <<'PY'
from harness.dataset import get_dataset
from harness.scripts import make_test_spec

spec = make_test_spec(get_dataset()[0])
print(spec.instance_id)
print(spec.setup_script[:500])
print("---")
print(spec.eval_script[:500])
PY
```

---

## Eval pipeline (summary)

Cognition's agent eval differs from the original SWE-bench LLM setting:

1. **Setup** — clone repo at `base_commit`, strip `git remote`, pre-create conda env  
2. **Agent run** — agent receives issue text + repo; may edit any files (45 min ceiling in original report)  
3. **Grading prep** — reset files touched by `test_patch` to pre-test state  
4. **Patch extraction** — collect agent diff from filesystem (excluding test files)  
5. **Apply order** — apply **agent patch**, then **test_patch**  
6. **Verify** — run fail-to-pass tests; all must pass  

See [docs/HARNESS.md](docs/HARNESS.md) for the full sequence with code references.

---

## Harness verification script

`scripts/verify_harness.py` checks ordering and hygiene invariants without running SWE-bench:

```bash
python scripts/verify_harness.py --mock --json
```

Checks include: git remote removed, test files reset before grading patch apply, agent patch before test patch, non-empty fail-to-pass manifest.

---

## License

MIT — see [LICENSE](LICENSE). SWE-bench dataset terms apply separately ([LICENSE.swebench](LICENSE.swebench)).
