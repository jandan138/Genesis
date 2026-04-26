# Linux WSLg Interactive Viewer Fallback Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make Linux interactive viewer startup automatically select a stable OpenGL environment, including software fallback on WSLg when hardware paths crash.

**Architecture:** Add a pure-Python viewer environment selector that runs in `Scene.__init__` before importing `Visualizer`. The selector probes candidate Linux viewer environments in subprocesses using a tiny plane-only Genesis scene, caches the winning result in-process, and applies the selected environment to the parent process. Keep explicit user environment choices authoritative.

**Tech Stack:** Python stdlib subprocess/json/os, pytest/monkeypatch, Genesis Scene initialization path, Linux environment variables

---

### Task 1: Add Failing Unit Tests For Viewer Environment Selection

**Files:**
- Create: `tests/test_interactive_viewer_env.py`
- Test: `/home/zhuzihou/dev/Genesis/.venv/bin/python -m pytest tests/test_interactive_viewer_env.py -v`

- [ ] **Step 1: Write failing tests for explicit env override, candidate selection, caching, and failure reporting**

- [ ] **Step 2: Run the test file and verify it fails because the helper module does not exist yet**

### Task 2: Implement The Selector Helper

**Files:**
- Create: `genesis/utils/interactive_viewer_env.py`
- Modify: `genesis/utils/__init__.py`
- Test: `/home/zhuzihou/dev/Genesis/.venv/bin/python -m pytest tests/test_interactive_viewer_env.py -v`

- [ ] **Step 1: Implement a helper module with no OpenGL imports**

The module should provide:

- a lightweight result structure for probe outcomes
- candidate generation for Linux viewer environments
- a subprocess probe runner using a tiny plane-only Genesis scene
- explicit env override detection
- process-local caching
- one public `prepare_interactive_viewer_env(show_viewer: bool)` entrypoint

- [ ] **Step 2: Re-run the unit tests and verify they pass**

### Task 3: Integrate The Selector Into Scene Initialization

**Files:**
- Modify: `genesis/engine/scene.py`
- Test: `/home/zhuzihou/dev/Genesis/.venv/bin/python -m pytest tests/test_interactive_viewer_env.py -v`

- [ ] **Step 1: Call the selector before importing `Visualizer`**

- [ ] **Step 2: Re-run the unit tests to verify integration did not break them**

### Task 4: Fresh Runtime Verification On WSLg

**Files:**
- Test: `genesis/engine/scene.py`
- Test: `examples/rigid/apply_external_force_torque.py`

- [ ] **Step 1: Verify a minimal viewer scene works without the wrapper**

Run:

```bash
timeout 40s /home/zhuzihou/dev/Genesis/.venv/bin/python -u - <<'PY'
import genesis as gs

gs.init(backend=gs.gpu)
scene = gs.Scene(
    viewer_options=gs.options.ViewerOptions(res=(320, 240), run_in_thread=True, max_FPS=30),
    profiling_options=gs.options.ProfilingOptions(show_FPS=False),
    show_viewer=True,
)
scene.add_entity(gs.morphs.Plane())
scene.build()
print("VIEWER_OK")
scene.viewer.stop()
PY
```

Expected output includes:

```text
Running on [NVIDIA GeForce RTX 4090] with backend gs.cuda.
Viewer created.
VIEWER_OK
```

- [ ] **Step 2: Verify an official GPU example works without the wrapper**

Run:

```bash
timeout 50s /home/zhuzihou/dev/Genesis/.venv/bin/python -u examples/rigid/apply_external_force_torque.py -v
```

Expected output includes:

```text
Running on [NVIDIA GeForce RTX 4090] with backend gs.cuda.
Viewer created.
```
