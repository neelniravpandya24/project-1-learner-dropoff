"""Download and extract the public Open University Learning Analytics Dataset (OULAD)."""

from __future__ import annotations

import hashlib
import zipfile
from pathlib import Path
from typing import Iterable

import requests

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"

EXPECTED_FILES = [
    "assessments.csv",
    "courses.csv",
    "studentAssessment.csv",
    "studentInfo.csv",
    "studentRegistration.csv",
    "studentVle.csv",
    "vle.csv",
]

# Public academic mirrors for OULAD anonymisedData.zip (CC-BY 4.0)
DOWNLOAD_URLS: list[str] = [
    "https://ndownloader.figshare.com/files/8606371",
    "https://archive.ics.uci.edu/static/public/349/open+university+learning+analytics+dataset.zip",
]


def _all_expected_present(raw_dir: Path, expected: Iterable[str]) -> bool:
    return all((raw_dir / name).exists() and (raw_dir / name).stat().st_size > 0 for name in expected)


def download_oulad(force: bool = False) -> Path:
    """Download OULAD archive and extract the 7 CSV files into data/raw."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    if not force and _all_expected_present(RAW_DIR, EXPECTED_FILES):
        print(f"All {len(EXPECTED_FILES)} OULAD CSV files already exist in {RAW_DIR}.")
        return RAW_DIR

    zip_path = RAW_DIR / "anonymisedData.zip"
    if force or not zip_path.exists() or zip_path.stat().st_size < 1_000_000:
        last_err: Exception | None = None
        for url in DOWNLOAD_URLS:
            try:
                print(f"Downloading OULAD from {url} ...")
                with requests.get(url, stream=True, timeout=120, allow_redirects=True) as resp:
                    resp.raise_for_status()
                    content_type = resp.headers.get("Content-Type", "")
                    if "html" in content_type.lower():
                        raise ValueError(f"Expected ZIP binary from {url}, got Content-Type={content_type}")
                    with open(zip_path, "wb") as f:
                        for chunk in resp.iter_content(chunk_size=1024 * 256):
                            if chunk:
                                f.write(chunk)
                if zipfile.is_zipfile(zip_path):
                    print(f"Downloaded valid ZIP ({zip_path.stat().st_size:,} bytes).")
                    break
                raise ValueError(f"Downloaded file from {url} is not a valid ZIP archive.")
            except Exception as exc:  # noqa: BLE001
                last_err = exc
                print(f"Failed from {url}: {exc}")
                if zip_path.exists():
                    zip_path.unlink()
        else:
            raise RuntimeError(f"Could not download OULAD from any public source. Last error: {last_err}")

    print(f"Extracting CSV files to {RAW_DIR} ...")
    with zipfile.ZipFile(zip_path, "r") as zf:
        for member in zf.infolist():
            if member.is_dir():
                continue
            member_name = Path(member.filename).name
            if member_name.endswith(".csv"):
                target = RAW_DIR / member_name
                with zf.open(member) as src, open(target, "wb") as dst:
                    dst.write(src.read())
                print(f"  Extracted {member_name} ({target.stat().st_size:,} bytes)")

    # Handle nested zip if UCI wraps anonymisedData.zip inside another zip
    nested_zips = [p for p in RAW_DIR.glob("*.zip") if p.name != "anonymisedData.zip"]
    if not _all_expected_present(RAW_DIR, EXPECTED_FILES):
        with zipfile.ZipFile(zip_path, "r") as zf:
            for member in zf.infolist():
                if member.filename.endswith(".zip"):
                    nested_path = RAW_DIR / Path(member.filename).name
                    with zf.open(member) as src, open(nested_path, "wb") as dst:
                        dst.write(src.read())
                    with zipfile.ZipFile(nested_path, "r") as nzf:
                        for nmember in nzf.infolist():
                            if nmember.is_dir():
                                continue
                            nname = Path(nmember.filename).name
                            if nname.endswith(".csv"):
                                target = RAW_DIR / nname
                                with nzf.open(nmember) as src, open(target, "wb") as dst:
                                    dst.write(src.read())
                                print(f"  Extracted from nested zip: {nname} ({target.stat().st_size:,} bytes)")

    if not _all_expected_present(RAW_DIR, EXPECTED_FILES):
        missing = [f for f in EXPECTED_FILES if not (RAW_DIR / f).exists()]
        raise FileNotFoundError(f"Missing expected OULAD files after extraction: {missing}")

    return RAW_DIR


def main() -> None:
    raw_dir = download_oulad(force=False)
    print("\nSHA-256 checksums of raw OULAD CSVs:")
    for fname in EXPECTED_FILES:
        fpath = raw_dir / fname
        sha = hashlib.sha256(fpath.read_bytes()).hexdigest()[:16]
        print(f"  {fname:25s} {fpath.stat().st_size:12,d} bytes  sha256:{sha}...")


if __name__ == "__main__":
    main()
