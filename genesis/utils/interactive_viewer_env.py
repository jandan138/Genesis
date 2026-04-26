from __future__ import annotations

import json
import os
import subprocess
import sys
import textwrap
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Mapping, MutableMapping

import genesis as gs


_PROBE_DISABLE_ENV = "GS_SKIP_INTERACTIVE_VIEWER_ENV_PROBE"
_PROBE_SELECTED_ENV = "GS_INTERACTIVE_VIEWER_ENV_SELECTED"
_PROBE_TIMEOUT_SEC = int(os.environ.get("GS_INTERACTIVE_VIEWER_ENV_PROBE_TIMEOUT_SEC", "12"))
_SOFTWARE_PROBE_TIMEOUT_SEC = int(os.environ.get("GS_INTERACTIVE_VIEWER_ENV_SOFTWARE_TIMEOUT_SEC", "20"))
_USER_OVERRIDE_ENV_KEYS = (
    "PYOPENGL_PLATFORM",
    "LIBGL_ALWAYS_SOFTWARE",
    "MESA_LOADER_DRIVER_OVERRIDE",
    "GALLIUM_DRIVER",
)


@dataclass(frozen=True)
class ViewerProbeCandidate:
    name: str
    env_updates: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class ViewerProbeResult:
    name: str
    success: bool
    exit_code: int | None = None
    env_updates: dict[str, str] = field(default_factory=dict)
    renderer: str | None = None
    is_software: bool = False
    details: str = ""


_DEFAULT_RESULT = ViewerProbeResult(name="default", success=True)
_EGL_RESULT = ViewerProbeResult(name="egl", success=True, env_updates={"PYOPENGL_PLATFORM": "egl"})
_GLX_RESULT = ViewerProbeResult(name="glx", success=True, env_updates={"PYOPENGL_PLATFORM": "glx"})
_SOFTWARE_EGL_RESULT = ViewerProbeResult(
    name="egl-software",
    success=True,
    env_updates={"PYOPENGL_PLATFORM": "egl", "LIBGL_ALWAYS_SOFTWARE": "1"},
    is_software=True,
)
_SOFTWARE_GLX_RESULT = ViewerProbeResult(
    name="glx-software",
    success=True,
    env_updates={"PYOPENGL_PLATFORM": "glx", "LIBGL_ALWAYS_SOFTWARE": "1"},
    is_software=True,
)

_CANDIDATES = (
    ViewerProbeCandidate("default"),
    ViewerProbeCandidate("egl", {"PYOPENGL_PLATFORM": "egl"}),
    ViewerProbeCandidate("glx", {"PYOPENGL_PLATFORM": "glx"}),
    ViewerProbeCandidate("egl-software", {"PYOPENGL_PLATFORM": "egl", "LIBGL_ALWAYS_SOFTWARE": "1"}),
    ViewerProbeCandidate("glx-software", {"PYOPENGL_PLATFORM": "glx", "LIBGL_ALWAYS_SOFTWARE": "1"}),
)

_CACHED_RESULTS: dict[str, ViewerProbeResult] = {}


def _default_cache_key(env: Mapping[str, str], platform: str) -> str:
    return "|".join(
        (
            platform,
            env.get("DISPLAY", ""),
            env.get("WAYLAND_DISPLAY", ""),
            env.get("XDG_SESSION_TYPE", ""),
            env.get("WSL_DISTRO_NAME", ""),
        )
    )


def _user_has_explicit_viewer_env(env: Mapping[str, str]) -> bool:
    return any(env.get(key) not in (None, "") for key in _USER_OVERRIDE_ENV_KEYS)


def _is_wsl(env: Mapping[str, str]) -> bool:
    if env.get("WSL_DISTRO_NAME"):
        return True
    try:
        return "microsoft" in Path("/proc/version").read_text().lower()
    except OSError:
        return False


def _candidate_sequence(env: Mapping[str, str]) -> tuple[ViewerProbeCandidate, ...]:
    if _is_wsl(env):
        return (
            _CANDIDATES[2],  # glx
            _CANDIDATES[4],  # glx-software
        )
    return _CANDIDATES


def _candidate_timeout_sec(candidate: ViewerProbeCandidate) -> int:
    if candidate.name.endswith("software"):
        return _SOFTWARE_PROBE_TIMEOUT_SEC
    return _PROBE_TIMEOUT_SEC


def _probe_script() -> str:
    return textwrap.dedent(
        """
        import json
        import genesis as gs

        gs.init(backend=gs.cpu)
        scene = gs.Scene(
            viewer_options=gs.options.ViewerOptions(res=(320, 240), run_in_thread=True, max_FPS=30),
            profiling_options=gs.options.ProfilingOptions(show_FPS=False),
            show_viewer=True,
        )
        scene.add_entity(gs.morphs.Plane())
        scene.build(compile_kernels=False)

        pyrender_viewer = scene.visualizer.viewer._pyrender_viewer
        renderer = pyrender_viewer.context.get_info().get_renderer()
        result = {
            "renderer": renderer,
            "is_software": bool(getattr(pyrender_viewer, "_is_software", False)),
        }
        print("GS_VIEWER_PROBE_RESULT=" + json.dumps(result))

        scene.viewer.stop()
        gs.destroy()
        """
    )


def _build_probe_env(
    candidate: ViewerProbeCandidate,
    env: Mapping[str, str],
) -> dict[str, str]:
    probe_env = dict(env)
    probe_env[_PROBE_DISABLE_ENV] = "1"
    repo_root = str(Path(gs.__file__).resolve().parents[1])
    probe_env["PYTHONPATH"] = f"{repo_root}{':' + probe_env['PYTHONPATH'] if probe_env.get('PYTHONPATH') else ''}"
    for key in _USER_OVERRIDE_ENV_KEYS:
        if key in probe_env and key not in candidate.env_updates:
            probe_env.pop(key, None)
    probe_env.update(candidate.env_updates)
    return probe_env


def _default_probe_runner(candidate: ViewerProbeCandidate, env: Mapping[str, str]) -> ViewerProbeResult:
    probe_env = _build_probe_env(candidate, env)
    timeout_sec = _candidate_timeout_sec(candidate)
    try:
        proc = subprocess.run(
            [sys.executable, "-u", "-X", "faulthandler", "-c", _probe_script()],
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout_sec,
            env=probe_env,
            cwd=str(Path(gs.__file__).resolve().parents[1]),
        )
    except subprocess.TimeoutExpired:
        return ViewerProbeResult(
            name=candidate.name,
            success=False,
            exit_code=None,
            env_updates=dict(candidate.env_updates),
            details=f"timeout after {timeout_sec}s",
        )

    if proc.returncode != 0:
        combined = "\n".join(part for part in (proc.stdout.strip(), proc.stderr.strip()) if part)
        return ViewerProbeResult(
            name=candidate.name,
            success=False,
            exit_code=proc.returncode,
            env_updates=dict(candidate.env_updates),
            details=combined[-1000:],
        )

    marker = "GS_VIEWER_PROBE_RESULT="
    payload = None
    for line in reversed(proc.stdout.splitlines()):
        if line.startswith(marker):
            payload = json.loads(line[len(marker) :])
            break

    if payload is None:
        return ViewerProbeResult(
            name=candidate.name,
            success=False,
            exit_code=proc.returncode,
            env_updates=dict(candidate.env_updates),
            details="probe completed without GS_VIEWER_PROBE_RESULT marker",
        )

    return ViewerProbeResult(
        name=candidate.name,
        success=True,
        exit_code=proc.returncode,
        env_updates=dict(candidate.env_updates),
        renderer=payload.get("renderer"),
        is_software=bool(payload.get("is_software", False)),
        details="probe succeeded",
    )


def prepare_interactive_viewer_env(
    show_viewer: bool,
    *,
    env: MutableMapping[str, str] | None = None,
    platform: str | None = None,
    probe_runner: Callable[[ViewerProbeCandidate, Mapping[str, str]], ViewerProbeResult] | None = None,
    use_cache: bool = True,
    cache_key: str | None = None,
) -> ViewerProbeResult | None:
    env = os.environ if env is None else env
    platform = sys.platform if platform is None else platform

    if not show_viewer or platform != "linux" or env.get(_PROBE_DISABLE_ENV) == "1":
        return None

    if not env.get("DISPLAY") and not env.get("WAYLAND_DISPLAY"):
        return None

    if _user_has_explicit_viewer_env(env) and env.get(_PROBE_SELECTED_ENV) != "1":
        return None

    probe_runner = _default_probe_runner if probe_runner is None else probe_runner
    cache_key = _default_cache_key(env, platform) if cache_key is None else cache_key

    if use_cache and cache_key in _CACHED_RESULTS:
        cached = _CACHED_RESULTS[cache_key]
        env.update(cached.env_updates)
        env[_PROBE_SELECTED_ENV] = "1"
        return cached

    failures: list[ViewerProbeResult] = []
    for candidate in _candidate_sequence(env):
        result = probe_runner(candidate, env)
        if result.success:
            env.update(result.env_updates)
            env[_PROBE_SELECTED_ENV] = "1"
            if use_cache:
                _CACHED_RESULTS[cache_key] = result
            if result.is_software and gs.logger is not None:
                gs.logger.warning(
                    "Interactive viewer hardware OpenGL probe failed on Linux. Falling back to software viewer path."
                )
            return result
        failures.append(result)

    summary = "; ".join(
        f"{failure.name}: exit={failure.exit_code} details={failure.details[:160]}" for failure in failures
    )
    attempted = ", ".join(candidate.name for candidate in _candidate_sequence(env))
    gs.raise_exception(
        f"Interactive viewer initialization failed on Linux after trying: {attempted}. Details: {summary}"
    )
