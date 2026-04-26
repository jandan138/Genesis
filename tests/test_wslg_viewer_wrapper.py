import subprocess
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
WRAPPER = REPO_ROOT / "scripts" / "run_wslg_genesis_viewer.sh"
EXAMPLE = REPO_ROOT / "examples" / "rigid" / "apply_external_force_torque.py"


def _parse_key_value_lines(output: str) -> dict[str, str]:
    parsed = {}
    for line in output.splitlines():
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        parsed[key] = value
    return parsed


def test_wslg_viewer_wrapper_dry_run_exports_expected_launch_env():
    result = subprocess.run(
        [str(WRAPPER), "--dry-run", str(EXAMPLE), "-v"],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr or result.stdout

    lines = _parse_key_value_lines(result.stdout)

    assert lines["REPO_ROOT"] == str(REPO_ROOT)
    assert lines["GENESIS_PYTHON"] == str(REPO_ROOT / ".venv" / "bin" / "python")
    assert lines["SCRIPT_PATH"] == str(EXAMPLE)
    assert lines["PYOPENGL_PLATFORM"] == "glx"
    assert lines["LIBGL_ALWAYS_SOFTWARE"] == "1"
    assert "/usr/lib/wsl/lib" in lines["LD_LIBRARY_PATH"]
    assert lines["PYTHONPATH"].split(":")[0] == str(REPO_ROOT)
    assert lines["target_execution_genesis_file"] == str(REPO_ROOT / "genesis" / "__init__.py")
    assert "command=" in result.stdout
