import json
import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pytest
import rasterio
from google.api_core.exceptions import NotFound
from google.cloud import storage
from rasterio.transform import from_origin

from snow_melt_static import forecast, snow
from snow_melt_static.regions import load_region


@pytest.mark.parametrize(
    "failure", [None, "missing", "display", "display_missing", "corrupt_display", "conflict"]
)
def test_segmented_publication(tmp_path, monkeypatch, failure):
    region = load_region("pnw")
    static = tmp_path / "processed/static/pnw"
    static.mkdir(parents=True)
    mount = tmp_path / "bucket"
    pointer = mount / "runs/pnw/latest-publication.json"
    pointer.parent.mkdir(parents=True)
    pointer.write_text("previous")
    monkeypatch.setenv("API_DATA_ROOT", str(tmp_path))
    monkeypatch.setenv("SNOW_MELT_PUBLISH_MOUNT", str(mount))
    monkeypatch.setenv("SNOW_MELT_GCS_DATA_BUCKET", "test")
    monkeypatch.setattr(forecast, "SEGMENT_SIZE", 512)
    cache = {}

    def restore(key, path):
        if key not in cache:
            return False
        path.write_bytes(cache[key])
        return True

    monkeypatch.setattr(snow, "restore", restore)
    monkeypatch.setattr(snow, "store", lambda key, path: cache.setdefault(key, path.read_bytes()))
    monkeypatch.setattr(forecast, "load_forecasts", lambda *a, **k: [])
    monkeypatch.setattr(forecast, "save_forecast", lambda *a, **k: None)

    class Blob:
        generation = 5

        def __init__(self, name):
            self.path = mount / name

        def upload_from_filename(self, filename, *, if_generation_match, checksum):
            assert if_generation_match == 0 and checksum == "crc32c"
            self.path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(filename, self.path)

        def exists(self, **kwargs):
            if failure == "missing" and "512_0" in str(self.path):
                return False
            if failure == "display_missing" and self.path.name.endswith(".display.tif"):
                return False
            return self.path.exists()

        def reload(self, **kwargs):
            if not self.path.exists():
                raise NotFound("missing")

        def upload_from_string(self, content, *, if_generation_match, **kwargs):
            assert if_generation_match == 5
            if failure == "conflict":
                raise OSError("generation changed")
            self.path.write_text(content)

    class Client:
        def bucket(self, name):
            return self

        blob = Blob

    monkeypatch.setattr(storage, "Client", Client)
    transform = from_origin(500000, 5000000, 30, 30)
    crs = rasterio.crs.CRS.from_epsg(32610)
    shape = (517, 525)
    rows, cols = np.indices(shape)
    for name, data in {
        "dem": 1200 + rows,
        "elevation": 1200 + rows,
        "solar_exposure": cols / 600,
        "northness": rows / 600,
        "southness": cols / 600,
        "canopy": cols % 100,
        "depth": 10 + cols / 12,
        "swe": rows / 100,
    }.items():
        path = static / f"{name}_30m.tif"
        with rasterio.open(
            path,
            "w",
            driver="GTiff",
            width=shape[1],
            height=shape[0],
            count=1,
            dtype="float32",
            crs=crs,
            transform=transform,
            nodata=-9999,
        ) as ds:
            data = data.astype("float32")
            data[510, 511] = -9999
            ds.write(data, 1)
    now = datetime(2026, 12, 1, tzinfo=UTC)
    monkeypatch.setattr(
        snow,
        "download_latest_nohrsc",
        lambda *a: (static / "depth_30m.tif", static / "swe_30m.tif", now.isoformat(), "test"),
    )
    monkeypatch.setattr(forecast, "utc_now", now.isoformat)
    weather = {
        "weather_transform": transform,
        "weather_crs": crs,
        "start_time": now.isoformat(),
        "valid_time": (now + timedelta(hours=12)).isoformat(),
        "temperature_c": np.full(shape, -2, dtype="float32"),
        "precipitation_mm": np.full(shape, 10, dtype="float32"),
    }
    metadata = {
        "retrieval_timestamp": now.isoformat(),
        "issue_time": now.isoformat(),
        "updated_at": None,
        "grid_data_url": [],
        "grid_resolution_m": 30,
    }
    monkeypatch.setattr(forecast, "_get_ndfd_intervals", lambda *a, **k: (metadata, [weather]))
    monkeypatch.setattr(forecast, "get_analyses", lambda *a: ([], transform, crs))
    monkeypatch.setenv("SNOW_MELT_PUBLISH_MODE", "gcs")
    if failure == "display":
        def fail_display(*args, **kwargs):
            raise OSError("display raster failed")

        monkeypatch.setattr(forecast, "_write_display_raster", fail_display)
    if failure == "corrupt_display":
        write_display = forecast._write_display_raster

        def corrupt_display(source, destination):
            result = write_display(source, destination)
            with destination.open("ab") as output:
                output.write(b"changed")
            return result

        monkeypatch.setattr(forecast, "_write_display_raster", corrupt_display)
    if failure:
        with pytest.raises(ValueError if failure == "corrupt_display" else OSError):
            forecast.publish_current_and_forecast(region)
        assert pointer.read_text() == "previous"
        return

    published = forecast.publish_current_and_forecast(region)
    assert json.loads(pointer.read_text()) == published
    assert not list((tmp_path / "runs").rglob("*.tif"))
    warm = forecast.publish_current_and_forecast(region)
    assert json.loads(Path(warm["current_manifest_path"]).read_text())["baseline_cache_hit"]
    monkeypatch.setenv("SNOW_MELT_PUBLISH_MODE", "local")
    local = forecast.publish_current_and_forecast(region)
    for key in ("current_manifest_path", "forecast_manifest_path"):
        remote = Path(published[key]).parent
        original = Path(local[key]).parent
        full_resolution = [path for path in original.glob("*.tif") if not path.name.endswith(".display.tif")]
        assert len(list(remote.glob("*.vrt"))) == len(full_resolution)
        for path in full_resolution:
            with (
                rasterio.open(path) as expected,
                rasterio.open(remote / path.with_suffix(".vrt").name) as actual,
            ):
                assert actual.descriptions == expected.descriptions
                assert actual.nodata == expected.nodata
                np.testing.assert_array_equal(actual.read(), expected.read())
        display_files = list(original.glob("*.display.tif"))
        assert len(display_files) == (2 if key == "current_manifest_path" else len(full_resolution))
        for path in display_files:
            with rasterio.open(path) as expected, rasterio.open(remote / path.name) as actual:
                assert actual.crs == expected.crs
                assert actual.transform == expected.transform
                assert 0 < actual.transform.a <= 200
                assert 0 < -actual.transform.e <= 200
                assert actual.nodata == -9999
                np.testing.assert_allclose(actual.read(), expected.read(), atol=1e-5)
