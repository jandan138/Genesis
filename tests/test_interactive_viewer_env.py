from dataclasses import replace

import pytest

import genesis as gs
from genesis.utils import interactive_viewer_env as ive


def test_prepare_interactive_viewer_env_skips_when_user_explicitly_selected_platform(monkeypatch):
    monkeypatch.setattr(ive, "_is_wsl", lambda env: False)
    env = {"PYOPENGL_PLATFORM": "glx"}
    calls = []

    def probe_runner(*args, **kwargs):
        calls.append((args, kwargs))
        raise AssertionError("probe should not run when user env is explicit")

    result = ive.prepare_interactive_viewer_env(
        show_viewer=True,
        env=env,
        platform="linux",
        probe_runner=probe_runner,
        use_cache=False,
    )

    assert result is None
    assert calls == []
    assert env["PYOPENGL_PLATFORM"] == "glx"


def test_prepare_interactive_viewer_env_selects_first_successful_candidate(monkeypatch):
    monkeypatch.setattr(ive, "_is_wsl", lambda env: False)
    env = {"DISPLAY": ":0"}
    attempted = []

    software_result = replace(
        ive._SOFTWARE_GLX_RESULT,
        renderer="llvmpipe (LLVM 12.0.0, 256 bits)",
        details="software glx ok",
    )

    def probe_runner(candidate, env):
        attempted.append(candidate.name)
        if candidate.name == "default":
            return ive.ViewerProbeResult(
                name=candidate.name,
                success=False,
                exit_code=139,
                details="segmentation fault",
            )
        if candidate.name == "egl":
            return ive.ViewerProbeResult(
                name=candidate.name,
                success=False,
                exit_code=1,
                details="no valid context",
            )
        if candidate.name in {"glx", "egl-software"}:
            return ive.ViewerProbeResult(
                name=candidate.name,
                success=False,
                exit_code=1,
                details=f"{candidate.name} failed",
            )
        if candidate.name == "glx-software":
            return software_result
        raise AssertionError(f"unexpected candidate: {candidate.name}")

    result = ive.prepare_interactive_viewer_env(
        show_viewer=True,
        env=env,
        platform="linux",
        probe_runner=probe_runner,
        use_cache=False,
    )

    assert attempted == ["default", "egl", "glx", "egl-software", "glx-software"]
    assert result.success is True
    assert result.name == "glx-software"
    assert env["PYOPENGL_PLATFORM"] == "glx"
    assert env["LIBGL_ALWAYS_SOFTWARE"] == "1"


def test_prepare_interactive_viewer_env_reuses_cached_result_without_reprobing(monkeypatch):
    monkeypatch.setattr(ive, "_is_wsl", lambda env: False)
    env = {"DISPLAY": ":0"}
    calls = []

    def probe_runner(candidate, env):
        calls.append(candidate.name)
        return replace(
            ive._GLX_RESULT,
            renderer="D3D12 (NVIDIA GeForce RTX 4090)",
            details="glx ok",
        )

    first = ive.prepare_interactive_viewer_env(
        show_viewer=True,
        env=env,
        platform="linux",
        probe_runner=probe_runner,
        use_cache=True,
        cache_key="linux-display",
    )
    second = ive.prepare_interactive_viewer_env(
        show_viewer=True,
        env=env,
        platform="linux",
        probe_runner=probe_runner,
        use_cache=True,
        cache_key="linux-display",
    )

    assert calls == ["default"]
    assert first == second


def test_prepare_interactive_viewer_env_raises_useful_error_when_all_candidates_fail(monkeypatch):
    monkeypatch.setattr(ive, "_is_wsl", lambda env: False)
    env = {"DISPLAY": ":0"}

    def probe_runner(candidate, env):
        return ive.ViewerProbeResult(
            name=candidate.name,
            success=False,
            exit_code=1,
            details=f"{candidate.name} failed",
        )

    with pytest.raises(gs.GenesisException, match="Interactive viewer initialization failed"):
        ive.prepare_interactive_viewer_env(
            show_viewer=True,
            env=env,
            platform="linux",
            probe_runner=probe_runner,
            use_cache=False,
        )
