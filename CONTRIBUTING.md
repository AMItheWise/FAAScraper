# Contributing

## Setup

```powershell
py -3.11 -m pip install -r requirements-dev.txt
```

## Run tests

```powershell
py -3.11 -m pytest -q
```

## Contribution checklist

- Keep changes focused and reviewable.
- Add or update tests for behavior changes.
- Do not commit generated artifacts from `output/` or `/.work`.
- Keep README and config examples aligned with code behavior.

## Pull request expectations

- Explain what changed and why.
- Include before/after behavior for pipeline logic changes.
- Call out any filter default changes explicitly.
