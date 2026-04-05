from __future__ import annotations

import shutil
import subprocess
import time
import zipfile
from pathlib import Path
from typing import Iterable

import requests


def download_zip(
    url: str,
    destination: Path,
    max_retries: int = 4,
    timeout_seconds: int = 120,
    chunk_size: int = 1024 * 1024,
) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = destination.with_suffix(destination.suffix + ".part")

    last_error: Exception | None = None
    for attempt in range(1, max_retries + 1):
        try:
            with requests.get(
                url,
                stream=True,
                timeout=timeout_seconds,
                headers={"User-Agent": "faa-mailer/1.0"},
            ) as response:
                response.raise_for_status()
                with tmp_path.open("wb") as file_handle:
                    for chunk in response.iter_content(chunk_size=chunk_size):
                        if chunk:
                            file_handle.write(chunk)
            tmp_path.replace(destination)
            return destination
        except Exception as exc:  # pragma: no cover - defensive network handling
            last_error = exc
            if tmp_path.exists():
                tmp_path.unlink()
            if attempt < max_retries:
                time.sleep(2 ** (attempt - 1))
            else:
                break

    try:
        return _download_with_curl(url=url, destination=destination, timeout_seconds=timeout_seconds)
    except Exception as curl_exc:  # pragma: no cover - fallback path
        if last_error is not None:
            raise RuntimeError(
                f"Failed to download FAA ZIP from {url}. "
                f"requests error: {last_error}; curl fallback error: {curl_exc}"
            ) from curl_exc
        raise RuntimeError(f"Failed to download FAA ZIP from {url}") from curl_exc

    raise RuntimeError(f"Failed to download FAA ZIP from {url}") from last_error


def _download_with_curl(url: str, destination: Path, timeout_seconds: int) -> Path:
    curl_path = shutil.which("curl.exe") or shutil.which("curl")
    if curl_path is None:
        raise RuntimeError("curl is not available on PATH.")

    tmp_path = destination.with_suffix(destination.suffix + ".part")
    if tmp_path.exists():
        tmp_path.unlink()

    command = [
        curl_path,
        "-fL",
        "--retry",
        "5",
        "--retry-all-errors",
        "--retry-delay",
        "2",
        "--connect-timeout",
        "30",
        "--max-time",
        str(timeout_seconds),
        "-o",
        str(tmp_path),
        url,
    ]

    completed = subprocess.run(command, capture_output=True, text=True)
    if completed.returncode != 0:
        if tmp_path.exists():
            tmp_path.unlink()
        stderr = (completed.stderr or "").strip()
        raise RuntimeError(f"curl failed with exit code {completed.returncode}: {stderr}")

    tmp_path.replace(destination)
    return destination


def extract_required_files(
    zip_path: Path,
    output_dir: Path,
    required_files: Iterable[str] = ("MASTER.txt", "ACFTREF.txt"),
) -> dict[str, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    required_map = {name.lower(): name for name in required_files}
    matched_entries: dict[str, str] = {}

    with zipfile.ZipFile(zip_path, "r") as archive:
        for entry in archive.namelist():
            entry_name = Path(entry).name
            lowered = entry_name.lower()
            if lowered in required_map and lowered not in matched_entries:
                matched_entries[lowered] = entry

        missing = set(required_map) - set(matched_entries)
        if missing:
            missing_display = ", ".join(sorted(required_map[m] for m in missing))
            raise FileNotFoundError(
                f"Missing expected FAA files in ZIP: {missing_display}"
            )

        extracted: dict[str, Path] = {}
        for lowered, entry in matched_entries.items():
            canonical_name = required_map[lowered]
            destination = output_dir / canonical_name
            with archive.open(entry, "r") as source, destination.open("wb") as target:
                shutil.copyfileobj(source, target)
            extracted[canonical_name] = destination

    return extracted
