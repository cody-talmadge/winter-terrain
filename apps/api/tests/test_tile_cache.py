from contextlib import nullcontext
from pathlib import Path

import rasterio
from fastapi.testclient import TestClient

from snow_melt_api import snow_layers
from snow_melt_api.main import app


def test_versioned_tiles_never_serve_a_different_publication(tmp_path: Path, monkeypatch) -> None:
    current = {"run_id": "current-a", "run_timestamp": "2026-01-01T00:00:00Z"}
    forecast = {
        "run_id": "forecast-a",
        "current_run_id": "current-a",
        "frames": [{"index": 0, "depth_path": "frame.tif"}],
    }
    (tmp_path / "snow_depth_modeled_30m.tif").touch()
    (tmp_path / "frame.tif").touch()
    monkeypatch.setattr(snow_layers, "latest_run", lambda root: (current, tmp_path))
    monkeypatch.setattr(snow_layers, "latest_forecast_run", lambda root: (forecast, tmp_path))
    monkeypatch.setattr(rasterio, "open", lambda path: nullcontext(object()))
    monkeypatch.setattr(
        snow_layers,
        "_reproject_band",
        lambda source, destination, transform, resampling: destination.fill(1),
    )
    client = TestClient(app)

    metadata = client.get("/api/metadata/latest").json()
    forecast_metadata = client.get("/api/forecast/latest").json()
    assert "tileUrl" not in metadata
    assert (
        forecast_metadata["snapshots"][0]["tileUrl"]
        == "/api/tiles/v9/forecast/current-a/forecast-a/0/{z}/{x}/{y}.png"
    )

    snow_url = "/api/tiles/v7/snow/current-a/modeled_depth/10/163/366.png"
    forecast_url = "/api/tiles/v7/forecast/current-a/forecast-a/0/10/163/366.png"
    assert client.get(snow_url).status_code == 404
    for url in (forecast_url,):
        response = client.get(url)
        assert response.status_code == 200
        assert response.headers["cache-control"] == "public, max-age=31536000, immutable"
    assert client.get("/api/tiles/snow/modeled_depth/10/163/366.png").status_code == 404
    assert client.get("/api/tiles/forecast/0/10/163/366.png").headers["cache-control"] == "no-cache"

    current["run_id"] = "current-b"
    forecast["run_id"] = "forecast-b"
    forecast["current_run_id"] = "current-b"
    assert client.get(snow_url).status_code == 404
    assert client.get(forecast_url).status_code == 404
    assert (
        client.get("/api/tiles/v7/forecast/current-b/forecast-a/0/10/163/366.png").status_code
        == 404
    )


def test_display_tiles_select_by_zoom_and_preserve_v7(tmp_path: Path, monkeypatch) -> None:
    current = {
        "run_id": "current-a",
        "outputs": {
            "snow_depth_modeled": {"display_path": "current-display.tif"},
            "snow_depth_baseline": {"display_path": "baseline-display.tif"},
        },
    }
    forecast = {
        "run_id": "forecast-a", "current_run_id": "current-a",
        "frames": [{"index": 0, "depth_path": "frame.tif", "display_depth_path": "display.tif"}],
    }
    for name in ("snow_depth_modeled_30m.tif", "current-display.tif", "baseline-display.tif", "frame.tif", "display.tif"):
        (tmp_path / name).touch()
    monkeypatch.setattr(snow_layers, "latest_run", lambda root: (current, tmp_path))
    monkeypatch.setattr(snow_layers, "latest_forecast_run", lambda root: (forecast, tmp_path))
    opened = []
    monkeypatch.setattr(rasterio, "open", lambda path: (opened.append(path.name), nullcontext(object()))[1])
    monkeypatch.setattr(snow_layers, "_reproject_band", lambda source, dst, transform, resampling: dst.fill(1))
    client = TestClient(app)
    forecast_root = "/api/tiles/{}/forecast/current-a/forecast-a/0/{}/1/1.png"
    for url, expected in (
        (forecast_root.format("v9", 8), "display.tif"),
        (forecast_root.format("v9", 9), "frame.tif"),
        (forecast_root.format("v8", 8), "display.tif"),
        (forecast_root.format("v8", 9), "frame.tif"),
        (forecast_root.format("v7", 8), "frame.tif"),
    ):
        assert client.get(url).status_code == 200
        assert opened[-1] == expected
    (tmp_path / "display.tif").unlink()
    assert client.get(forecast_root.format("v8", 8)).status_code == 503
    forecast["frames"][0]["display_depth_path"] = "../other.tif"
    assert client.get(forecast_root.format("v8", 8)).status_code == 503
    del forecast["frames"][0]["display_depth_path"]
    assert client.get(forecast_root.format("v8", 8)).status_code == 200
    assert opened[-1] == "frame.tif"
