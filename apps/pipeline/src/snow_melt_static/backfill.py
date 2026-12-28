"""Create display rasters for a published release without rerunning the model."""

from __future__ import annotations

import json
import os
import tempfile
import uuid
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import rasterio

from snow_melt_static.forecast import _CloudRelease, _prepare_display_products
from snow_melt_static.manifest import checksum_file, utc_now
from snow_melt_static.paths import runs_dir
from snow_melt_static.regions import RegionConfig


def _inside(path: Path, root: Path) -> Path:
    path = Path(os.path.normpath(str(path)))
    try:
        path.relative_to(root)
    except ValueError:
        raise ValueError(f"Publication path outside region releases: {path}") from None
    return path


def _clone_vrt(source: Path, destination: Path, release_root: Path) -> None:
    """Keep the original immutable segments and reference them from the new release."""
    if source.suffix != ".vrt" or not source.is_file():
        raise ValueError(f"Backfill requires an existing segmented VRT: {source}")
    tree = ET.parse(source)
    sources = tree.findall(".//SourceFilename")
    if not sources:
        raise ValueError(f"VRT has no source segments: {source}")
    for item in sources:
        if not item.text:
            raise ValueError(f"VRT has an empty source path: {source}")
        path = Path(item.text)
        if item.get("relativeToVRT") == "1":
            path = source.parent / path
        if not path.is_absolute():
            raise ValueError(f"VRT source path is not absolute: {path}")
        item.text = str(_inside(path, release_root))
        item.set("relativeToVRT", "0")
    tree.write(destination, encoding="utf-8")


def backfill_display_rasters(region: RegionConfig) -> dict[str, Any]:
    """Publish a new release using the existing model outputs and new display rasters.

    The cloned VRTs refer to the source release's segments, so those immutable
    source objects must be retained as long as the backfilled release is in use.
    """
    with rasterio.Env(GDAL_CACHEMAX=128 * 1024 * 1024):
        return _backfill_display_rasters(region)


def _backfill_display_rasters(region: RegionConfig) -> dict[str, Any]:
    release = _CloudRelease(region)
    if release.generation == 0:
        raise ValueError("No published release is available for backfill")
    pointer = json.loads(release.pointer.download_as_text(if_generation_match=release.generation))
    mount = Path(os.getenv("SNOW_MELT_PUBLISH_MOUNT", "/mnt/snow-data"))
    release_root = mount / release.root / "releases"
    current_path = _inside(Path(pointer["current_manifest_path"]), release_root)
    forecast_path = _inside(Path(pointer["forecast_manifest_path"]), release_root)
    if current_path.name != "run_manifest.json" or forecast_path.name != "run_manifest.json":
        raise ValueError("Invalid publication manifest path")
    current = json.loads(current_path.read_text(encoding="utf-8"))
    forecast = json.loads(forecast_path.read_text(encoding="utf-8"))
    if (
        current.get("run_id") != pointer.get("current_run_id")
        or forecast.get("run_id") != pointer.get("forecast_run_id")
        or forecast.get("current_run_id") != current.get("run_id")
    ):
        raise ValueError("Current and forecast publication identifiers do not match")
    if not forecast.get("frames"):
        raise ValueError("The published release has no forecast frames")

    def display_exists(directory: Path, record: dict[str, Any], field: str) -> bool:
        name = record.get(field)
        checksum = record.get("display_checksum_sha256")
        return (
            isinstance(name, str)
            and bool(name)
            and Path(name).name == name
            and isinstance(checksum, str)
            and len(checksum) == 64
            and (directory / name).is_file()
        )

    if all(
        display_exists(current_path.parent, current["outputs"][key], "display_path")
        for key in ("snow_depth_modeled", "snow_depth_baseline")
    ) and all(
        display_exists(forecast_path.parent, frame, "display_depth_path")
        for frame in forecast["frames"]
    ):
        return {**pointer, "backfill_skipped": "display rasters already exist"}

    original_id = current["run_id"]
    new_id = f"display_{datetime.now(UTC):%Y%m%dT%H%M%SZ}_{uuid.uuid4().hex[:12]}"
    scratch = runs_dir(region.processed_slug)
    scratch.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="display-backfill-", dir=scratch) as temp:
        root = Path(temp)
        current_dir, sequence_dir = root / "current", root / "forecast"
        current_dir.mkdir()
        sequence_dir.mkdir()
        for record in current["outputs"].values():
            name = Path(record["path"]).name
            source, target = current_path.parent / name, current_dir / name
            _clone_vrt(source, target, release_root)
            record["path"] = str(target)
            record["checksum_sha256"] = checksum_file(target)
        for frame in forecast["frames"]:
            name = frame.get("depth_path")
            if not isinstance(name, str) or not name or Path(name).name != name:
                raise ValueError("Invalid forecast frame path")
            target = sequence_dir / name
            _clone_vrt(forecast_path.parent / name, target, release_root)
            frame["checksum_sha256"] = checksum_file(target)
        current["run_id"] = new_id
        current["display_backfill_source_run_id"] = original_id
        forecast["current_run_id"] = new_id
        forecast["run_id"] = f"forecast_{new_id}"
        forecast["display_backfill_source_run_id"] = pointer["forecast_run_id"]
        _prepare_display_products(current_dir, current, sequence_dir, forecast["frames"])
        (sequence_dir / "run_manifest.json").write_text(json.dumps(forecast, indent=2) + "\n")
        published = {
            "published_at": utc_now(),
            "current_run_id": new_id,
            "forecast_run_id": forecast["run_id"],
            "display_backfill_source_release_id": pointer.get("release_id", original_id),
        }
        return release.publish(current_dir, current, published, sequence_dir)
