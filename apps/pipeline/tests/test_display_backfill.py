import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin
from rasterio.windows import Window

from snow_melt_static import backfill, forecast
from snow_melt_static.manifest import checksum_file
from snow_melt_static.snow import OUTPUTS


@pytest.fixture
def published_release(tmp_path, monkeypatch):
    mount = tmp_path / 'mount'
    region_root = mount / 'runs/pnw/releases'
    original = region_root / 'original'
    current, sequence = original / 'current', original / 'forecast'
    for directory in (current, sequence):
        (directory / 'segments/0_0').mkdir(parents=True)
    transform = from_origin(500000, 5000000, 30, 30)
    crs = rasterio.crs.CRS.from_epsg(32610)
    profile = {'driver': 'GTiff', 'width': 60, 'height': 60, 'count': 1,
               'dtype': 'float32', 'crs': crs, 'transform': transform, 'nodata': -9999}
    windows = [Window(0, 0, 60, 60)]

    def make_vrt(directory, filename):
        with rasterio.open(directory / 'segments/0_0' / filename, 'w', **profile) as dst:
            values = np.full((60, 60), 25, dtype='float32')
            values[:10, :10] = -9999
            dst.write(values, 1)
        forecast._mosaic(directory, filename, profile, windows, (None,), -9999)
        return directory / Path(filename).with_suffix('.vrt').name

    outputs = {}
    for key, filename in OUTPUTS.items():
        path = make_vrt(current, filename)
        outputs[key] = {'path': str(path), 'checksum_sha256': checksum_file(path)}
    frames = []
    for i in range(2):
        path = make_vrt(sequence, f'frame_{i:02}_depth_cm.tif')
        frames.append({'index': i, 'depth_path': path.name, 'checksum_sha256': checksum_file(path),
                       'valid_time': f'2026-01-01T{i:02}:00:00Z'})
    current_manifest = {'run_id': 'original', 'run_timestamp': '2026-01-01T00:00:00Z',
                        'outputs': outputs}
    forecast_manifest = {'run_id': 'forecast_original', 'current_run_id': 'original',
                         'run_timestamp': current_manifest['run_timestamp'], 'frames': frames}
    (current / 'run_manifest.json').write_text(json.dumps(current_manifest))
    (sequence / 'run_manifest.json').write_text(json.dumps(forecast_manifest))
    pointer = mount / 'runs/pnw/latest-publication.json'
    pointer.write_text(json.dumps({'current_run_id': 'original', 'forecast_run_id': 'forecast_original',
                                  'release_id': 'original', 'current_manifest_path': str(current / 'run_manifest.json'),
                                  'forecast_manifest_path': str(sequence / 'run_manifest.json')}))
    monkeypatch.setenv('SNOW_MELT_PUBLISH_MOUNT', str(mount))
    monkeypatch.setenv('API_DATA_ROOT', str(tmp_path / 'scratch'))

    state = {"conflict": False}

    class Blob:
        generation = 5

        def __init__(self, name):
            self.path = mount / name
        def upload_from_filename(self, filename, *, if_generation_match, checksum):
            assert if_generation_match == 0 and checksum == 'crc32c'
            self.path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(filename, self.path)
        def exists(self, **kwargs):
            return self.path.is_file()
        def download_as_text(self, *, if_generation_match):
            assert if_generation_match == 5
            return pointer.read_text()
        def upload_from_string(self, content, *, if_generation_match, **kwargs):
            assert if_generation_match == 5
            if state["conflict"]:
                raise OSError("publication changed")
            pointer.write_text(content)

    class Release(forecast._CloudRelease):
        def __init__(self, region):
            self.root = 'runs/pnw'
            self.generation = 5
            self.pointer = Blob('runs/pnw/latest-publication.json')
            self.bucket = self
        def blob(self, name):
            return Blob(name)

    monkeypatch.setattr(backfill, '_CloudRelease', Release)
    return SimpleNamespace(region=SimpleNamespace(processed_slug='pnw'), pointer=pointer,
                           original=original, mount=mount, state=state)


def test_backfill_clones_metadata_and_references_existing_segments(published_release):
    fixture = published_release
    original_pointer = json.loads(fixture.pointer.read_text())
    result = backfill.backfill_display_rasters(fixture.region)
    assert result['current_run_id'] != 'original'
    assert result['display_backfill_source_release_id'] == 'original'
    assert json.loads(fixture.pointer.read_text()) == result
    current = Path(result['current_manifest_path'])
    sequence = Path(result['forecast_manifest_path'])
    cm = json.loads(current.read_text())
    fm = json.loads(sequence.read_text())
    assert cm['run_timestamp'] == '2026-01-01T00:00:00Z'
    assert fm['current_run_id'] == cm['run_id']
    assert fm['frames'][1]['valid_time'] == '2026-01-01T01:00:00Z'
    for item in cm['outputs'].values():
        path = Path(item['path'])
        assert checksum_file(path) == item['checksum_sha256']
        assert str(fixture.original) in path.read_text()
    for item in fm['frames']:
        assert (sequence.parent / item['display_depth_path']).is_file()
        assert checksum_file(sequence.parent / item['depth_path']) == item['checksum_sha256']
    for key in ('snow_depth_modeled', 'snow_depth_baseline'):
        assert (current.parent / cm['outputs'][key]['display_path']).is_file()
    assert Path(original_pointer['current_manifest_path']).is_file()
    assert backfill.backfill_display_rasters(fixture.region)['backfill_skipped']


def test_backfill_failure_does_not_change_publication(published_release, monkeypatch):
    previous = published_release.pointer.read_text()
    def fail(*args, **kwargs):
        raise OSError('display generation failed')
    monkeypatch.setattr(forecast, '_write_display_raster', fail)
    with pytest.raises(OSError, match='display generation failed'):
        backfill.backfill_display_rasters(published_release.region)
    assert published_release.pointer.read_text() == previous


def test_backfill_does_not_replace_a_newer_publication(published_release):
    previous = published_release.pointer.read_text()
    published_release.state["conflict"] = True
    with pytest.raises(OSError, match="publication changed"):
        backfill.backfill_display_rasters(published_release.region)
    assert published_release.pointer.read_text() == previous


def test_rejects_vrt_references_outside_release_directory(tmp_path):
    source = tmp_path / 'source.vrt'
    source.write_text('<VRTDataset><VRTRasterBand><SimpleSource><SourceFilename relativeToVRT="1">../../outside.tif</SourceFilename></SimpleSource></VRTRasterBand></VRTDataset>')
    with pytest.raises(ValueError, match='outside region releases'):
        backfill._clone_vrt(source, tmp_path / 'target.vrt', tmp_path / 'releases')


def test_cloud_backfill_requires_and_releases_publish_lock(monkeypatch):
    from snow_melt_static import cloud_run_job

    monkeypatch.setenv('SNOW_MELT_JOB_KIND', 'backfill')
    monkeypatch.setattr(cloud_run_job, '_acquire_lock', lambda owner: False)
    with pytest.raises(RuntimeError, match='another publication'):
        cloud_run_job.main()
    released = []
    monkeypatch.setattr(cloud_run_job, '_acquire_lock', lambda owner: True)
    monkeypatch.setattr(cloud_run_job, '_release_lock', released.append)
    monkeypatch.setattr(cloud_run_job, 'load_region', lambda region: region)
    def fail(region):
        raise ValueError('backfill failed')
    monkeypatch.setattr(cloud_run_job, 'backfill_display_rasters', fail)
    with pytest.raises(ValueError, match='backfill failed'):
        cloud_run_job.main()
    assert len(released) == 1
