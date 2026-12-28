import json
import subprocess
import sys
from pathlib import Path


def test_deploy_guard_accepts_only_expected_timeout_change(tmp_path):
    script = Path(__file__).resolve().parents[3] / 'scripts/check_backend_plan.py'
    task = {'timeout': '7200s', 'containers': [{'image': 'old'}]}
    updated = {'timeout': '10800s', 'containers': [{'image': 'new'}]}
    def plan(after):
        return {'resource_changes': [{'address': 'google_cloud_run_v2_job.scheduled', 'change': {
            'actions': ['update'], 'before': {'template': [{'template': [task]}]},
            'after': {'template': [{'template': [after]}]},
        }}]}
    path = tmp_path / 'plan.json'
    path.write_text(json.dumps(plan(updated)))
    assert subprocess.run([sys.executable, str(script), str(path)], capture_output=True, check=False).returncode == 0
    path.write_text(json.dumps(plan({**updated, 'memory': 'unexpected'})))
    assert subprocess.run([sys.executable, str(script), str(path)], capture_output=True, check=False).returncode != 0
    path.write_text(json.dumps(plan({**updated, 'timeout': '14400s'})))
    assert subprocess.run([sys.executable, str(script), str(path)], capture_output=True, check=False).returncode != 0
