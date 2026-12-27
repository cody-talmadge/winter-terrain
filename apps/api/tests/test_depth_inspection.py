import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin
from rasterio.warp import transform

from snow_melt_api.snow_layers import _sample, _sample_bilinear


def test_bilinear_depth_sampling_interpolates_between_zero_and_snow(tmp_path):
    path = tmp_path / "depth.tif"
    data = np.zeros((3, 3), dtype="float32")
    data[1, 2] = 2.0
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=3,
        width=3,
        count=1,
        dtype=data.dtype,
        crs="EPSG:3857",
        transform=from_origin(0, 3, 1, 1),
        nodata=-9999.0,
    ) as dataset:
        dataset.write(data, 1)

    lon, lat = transform("EPSG:3857", "EPSG:4326", [2.1], [1.5])
    nearest, cell = _sample(path, lat[0], lon[0], None)
    interpolated, interpolated_cell = _sample_bilinear(path, lat[0], lon[0], None)
    zero_lon, zero_lat = transform("EPSG:3857", "EPSG:4326", [1.5], [1.5])
    exact_zero, _ = _sample_bilinear(path, zero_lat[0], zero_lon[0], None)

    assert nearest == 2.0
    assert interpolated == pytest.approx(1.2)
    assert exact_zero == 0.0
    assert cell == interpolated_cell == {"row": 1, "col": 2}


def test_publication_reads_across_four_segments(tmp_path, monkeypatch):
    from snow_melt_api import snow_layers

    sources = []
    for row in range(2):
        for col in range(2):
            name = f"{row}_{col}.tif"
            with rasterio.open(
                tmp_path / name,
                "w",
                driver="GTiff",
                width=1,
                height=1,
                count=1,
                crs="EPSG:3857",
                transform=from_origin(col, 2 - row, 1, 1),
                dtype="float32",
            ) as ds:
                ds.write(np.array([[1 + row * 2 + col]], dtype="float32"), 1)
            sources.append(f"""
                <SimpleSource>
                    <SourceFilename relativeToVRT="1">{name}</SourceFilename>
                    <SourceBand>1</SourceBand>
                    <SrcRect xOff="0" yOff="0" xSize="1" ySize="1"/>
                    <DstRect xOff="{col}" yOff="{row}" xSize="1" ySize="1"/>
                </SimpleSource>""")
    path = tmp_path / "snow_depth_modeled_30m.vrt"
    path.write_text(f"""
        <VRTDataset rasterXSize="2" rasterYSize="2">
            <SRS>EPSG:3857</SRS><GeoTransform>0,1,0,2,0,-1</GeoTransform>
            <VRTRasterBand dataType="Float32" band="1">{"".join(sources)}</VRTRasterBand>
        </VRTDataset>""")
    current = {"outputs": {"snow_depth_modeled": {"path": str(path)}}}
    forecast = {"frames": [{"depth_path": path.name}]}
    monkeypatch.setattr(snow_layers, "latest_run", lambda root: (current, tmp_path))
    monkeypatch.setattr(snow_layers, "latest_forecast_run", lambda root: (forecast, tmp_path))
    lon, lat = transform("EPSG:3857", "EPSG:4326", [1], [1])
    point = snow_layers.inspect_snow_point(tmp_path, lat[0], lon[0])
    frame = snow_layers.forecast_inspect(tmp_path, 0, lat[0], lon[0])
    assert point["snowDepthCm"] == pytest.approx(2.5)
    assert frame["snowDepthCm"] == pytest.approx(2.5)
    assert snow_layers.snow_tile_response(tmp_path, 1, 1, 0).media_type == "image/png"
