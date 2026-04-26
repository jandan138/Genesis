# Linux WSLg Interactive Viewer Fallback Design

## Goal

Make `show_viewer=True` safer by default on Linux, especially on WSLg, without requiring an external wrapper. The target behavior is:

- prefer hardware-accelerated interactive viewer paths when they are stable
- automatically fall back to a software OpenGL viewer path when hardware paths crash or fail
- preserve explicit user environment choices
- avoid hard-coding a WSL-only path as the only supported behavior

## Problem Summary

Current Linux viewer startup in [genesis/vis/viewer.py](/home/zhuzihou/dev/Genesis/genesis/vis/viewer.py:70) tries multiple OpenGL platforms in-process. On this WSLg machine:

- `gs.gpu` itself works when `/usr/lib/wsl/lib` is on `LD_LIBRARY_PATH`
- WSLg can create OpenGL 3.3 windows normally
- Genesis interactive viewer can still segfault on hardware paths
- `LIBGL_ALWAYS_SOFTWARE=1` with `PYOPENGL_PLATFORM=glx` avoids the crash and successfully creates the viewer

Additional debugging narrowed the failure boundary:

- an empty Genesis scene can create a hardware `glx` viewer successfully
- a `plane-only` scene on hardware `glx` can still core dump
- a `plane-only` scene on software `glx` succeeds

That means a useful probe must include at least one renderable primitive. A pure window/context probe is too weak.

## Recommended Approach

Add a Linux-only viewer environment selector that runs before importing `genesis.vis.Visualizer`.

When `show_viewer=True` on Linux and the user has not explicitly set viewer-related OpenGL environment variables, the selector will:

1. launch a short-lived subprocess
2. build a tiny Genesis CPU scene with `show_viewer=True` and one plane primitive
3. try candidate viewer environment configurations one by one
4. choose the first stable configuration
5. apply that configuration to the parent process before `Visualizer` imports any OpenGL-heavy modules

If all hardware-oriented candidates fail but a software candidate succeeds, Genesis will automatically fall back and emit a warning that the viewer is using software rendering while simulation backend selection remains unchanged.

## Candidate Order

For general Linux, candidate order should prefer current/default behavior first, then explicit hardware paths, then explicit software fallback paths:

1. default environment, no extra overrides
2. `PYOPENGL_PLATFORM=egl`
3. `PYOPENGL_PLATFORM=glx`
4. `PYOPENGL_PLATFORM=egl` with `LIBGL_ALWAYS_SOFTWARE=1`
5. `PYOPENGL_PLATFORM=glx` with `LIBGL_ALWAYS_SOFTWARE=1`

For WSL, the implementation may use a narrower sequence when broader probing is too expensive or unstable. The validated sequence on this machine is:

1. `PYOPENGL_PLATFORM=glx`
2. `PYOPENGL_PLATFORM=glx` with `LIBGL_ALWAYS_SOFTWARE=1`

Software fallback must remain the last candidate.

## User Override Rules

Automatic probing must be skipped when the user has already made an explicit viewer OpenGL choice. At minimum, skip probing if any of these are already set:

- `PYOPENGL_PLATFORM`
- `LIBGL_ALWAYS_SOFTWARE`
- `MESA_LOADER_DRIVER_OVERRIDE`
- `GALLIUM_DRIVER`

This keeps user intent in control and avoids surprising overrides.

## Integration Point

The selector should run inside [genesis/engine/scene.py](/home/zhuzihou/dev/Genesis/genesis/engine/scene.py:103), before:

```python
from genesis.vis import Visualizer
```

This matters because `genesis.vis` eventually imports several modules that bind OpenGL functions at import time. Selecting the environment before those imports gives the chosen platform the best chance of being used consistently.

## Internal Structure

Add a new helper module with no OpenGL imports, for example:

- `genesis/utils/interactive_viewer_env.py`

Responsibilities:

- determine whether automatic probing should run
- generate candidate environment configurations
- launch probe subprocesses
- parse probe results
- cache the winning configuration for the current process
- expose one function that `Scene` can call before importing `Visualizer`

The probe subprocess should be guarded by an internal env var so the child does not recursively trigger the same selector again.

The implementation may also use longer timeouts for software candidates than for hardware candidates, because software startup on WSLg is slower but still stable.

## Failure Handling

If no candidate succeeds:

- raise a clear exception summarizing which candidate configurations were tried
- include exit codes or timeout information
- suggest setting explicit environment variables manually as a fallback

If a software candidate is selected:

- log a warning from the parent process
- keep current viewer logging that reports software rendering context

## Testing Strategy

Use two levels of testing.

### Unit tests

Mock subprocess probe outcomes and verify:

- explicit user env skips probing
- Linux viewer probing chooses the first successful candidate
- software fallback candidate sets the expected environment variables
- repeated calls in one process reuse cached results
- total probe failure raises a useful exception

### Runtime verification

Run fresh end-to-end checks on this WSLg machine:

- minimal `show_viewer=True` Genesis scene without the wrapper
- official GPU example without the wrapper
- confirm hardware candidate failures no longer kill the parent process
- confirm successful fallback creates the viewer automatically

## Scope Boundaries

This design does not attempt to fix the underlying WSLg hardware OpenGL crash itself. It fixes the user-facing failure mode by isolating risky candidates in subprocess probes and selecting a safe default automatically.

That keeps the change focused, reversible, and suitable as a general Linux safeguard.
