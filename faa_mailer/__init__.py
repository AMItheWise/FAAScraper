from pathlib import Path

# Allow `python -m faa_mailer` from repo root while source lives under src/.
_pkg_dir = Path(__file__).resolve().parent
_src_pkg_dir = _pkg_dir.parent / "src" / "faa_mailer"

if _src_pkg_dir.exists():
    __path__.append(str(_src_pkg_dir))  # type: ignore[name-defined]
