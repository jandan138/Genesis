# Local Genesis WSLg Viewer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a reusable repo wrapper for launching Genesis interactive viewer under WSLg, then package the validated manual recipe and wrapper workflow as a global Codex skill.

**Architecture:** Keep the runtime fix outside Genesis core rendering code. Add one repo-local shell wrapper that forces the validated WSLg launch environment and proves imports resolve to `/home/zhuzihou/dev/Genesis`. Add one pytest file that verifies the wrapper in dry-run mode. Add one global skill that teaches both the direct environment recipe and the wrapper entrypoint.

**Tech Stack:** Bash, pytest, subprocess, local Genesis `.venv`, WSLg, CUDA-on-WSL shared libraries, Codex global skills

---

### Task 1: Add a Failing Wrapper Test

**Files:**
- Create: `tests/test_wslg_viewer_wrapper.py`
- Test: `uv run pytest tests/test_wslg_viewer_wrapper.py -v`

- [ ] **Step 1: Write the failing test**

Create `tests/test_wslg_viewer_wrapper.py` with a dry-run subprocess check for `scripts/run_wslg_genesis_viewer.sh`. The test must assert:

```python
assert result.returncode == 0
assert lines["REPO_ROOT"] == str(repo_root)
assert lines["GENESIS_PYTHON"] == str(repo_root / ".venv/bin/python")
assert lines["PYOPENGL_PLATFORM"] == "glx"
assert lines["LIBGL_ALWAYS_SOFTWARE"] == "1"
assert "/usr/lib/wsl/lib" in lines["LD_LIBRARY_PATH"]
assert lines["target_execution_genesis_file"] == str(repo_root / "genesis/__init__.py")
```

- [ ] **Step 2: Run the test to verify RED**

Run:

```bash
uv run pytest tests/test_wslg_viewer_wrapper.py -v
```

Expected: FAIL because `scripts/run_wslg_genesis_viewer.sh` does not exist yet.

### Task 2: Implement the Repo Wrapper

**Files:**
- Create: `scripts/run_wslg_genesis_viewer.sh`
- Modify: `tests/test_wslg_viewer_wrapper.py`
- Test: `uv run pytest tests/test_wslg_viewer_wrapper.py -v`

- [ ] **Step 1: Create the wrapper directory**

Run:

```bash
mkdir -p scripts
```

Expected: `scripts/` exists in the repo root.

- [ ] **Step 2: Write the wrapper**

Implement a Bash wrapper that:

```bash
export LD_LIBRARY_PATH="/usr/lib/wsl/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export LIBGL_ALWAYS_SOFTWARE="${LIBGL_ALWAYS_SOFTWARE:-1}"
export PYOPENGL_PLATFORM="${PYOPENGL_PLATFORM:-glx}"
export PYTHONPATH="$REPO_ROOT${PYTHONPATH:+:$PYTHONPATH}"
```

and prints a dry-run report with:

```text
REPO_ROOT=...
GENESIS_PYTHON=...
SCRIPT_PATH=...
LD_LIBRARY_PATH=...
PYTHONPATH=...
PYOPENGL_PLATFORM=glx
LIBGL_ALWAYS_SOFTWARE=1
target_execution_genesis_file=/home/zhuzihou/dev/Genesis/genesis/__init__.py
command=...
```

- [ ] **Step 3: Re-run the test to verify GREEN**

Run:

```bash
uv run pytest tests/test_wslg_viewer_wrapper.py -v
```

Expected: PASS.

### Task 3: Add the Global Skill

**Files:**
- Create: `/home/zhuzihou/.codex/skills/local-genesis-wslg-viewer/SKILL.md`
- Create: `/home/zhuzihou/.codex/skills/local-genesis-wslg-viewer/agents/openai.yaml`
- Create: `/home/zhuzihou/.codex/skills/local-genesis-wslg-viewer/scripts/run_with_local_genesis_wslg_viewer.sh`
- Test: `/home/zhuzihou/.codex/skills/local-genesis-wslg-viewer/`

- [ ] **Step 1: Write the skill doc**

The skill must document both launch approaches:

```text
1. Manual recipe:
   LD_LIBRARY_PATH=/usr/lib/wsl/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH} \
   LIBGL_ALWAYS_SOFTWARE=1 \
   PYOPENGL_PLATFORM=glx \
   /home/zhuzihou/dev/Genesis/.venv/bin/python <script.py>

2. Preferred wrapper:
   /home/zhuzihou/dev/Genesis/scripts/run_wslg_genesis_viewer.sh <script.py> [args...]
```

- [ ] **Step 2: Add a skill helper script**

Create a thin helper script that delegates to the repo wrapper:

```bash
exec /home/zhuzihou/dev/Genesis/scripts/run_wslg_genesis_viewer.sh "$@"
```

- [ ] **Step 3: Verify the helper dry-run path**

Run:

```bash
/home/zhuzihou/.codex/skills/local-genesis-wslg-viewer/scripts/run_with_local_genesis_wslg_viewer.sh \
  --dry-run /home/zhuzihou/dev/Genesis/examples/rigid/apply_external_force_torque.py -v
```

Expected: dry-run output matches the repo wrapper output.

### Task 4: Run Fresh End-to-End Verification

**Files:**
- Test: `scripts/run_wslg_genesis_viewer.sh`
- Test: `examples/rigid/apply_external_force_torque.py`

- [ ] **Step 1: Verify the wrapper test still passes**

Run:

```bash
uv run pytest tests/test_wslg_viewer_wrapper.py -v
```

Expected: PASS.

- [ ] **Step 2: Verify `gs.gpu` plus viewer with the repo wrapper**

Run:

```bash
timeout 50s scripts/run_wslg_genesis_viewer.sh examples/rigid/apply_external_force_torque.py -v
```

Expected output includes:

```text
Running on [NVIDIA GeForce RTX 4090] with backend gs.cuda.
Viewer created.
```

- [ ] **Step 3: Verify the global skill helper**

Run:

```bash
timeout 50s /home/zhuzihou/.codex/skills/local-genesis-wslg-viewer/scripts/run_with_local_genesis_wslg_viewer.sh \
  /home/zhuzihou/dev/Genesis/examples/rigid/apply_external_force_torque.py -v
```

Expected output includes:

```text
Running on [NVIDIA GeForce RTX 4090] with backend gs.cuda.
Viewer created.
```
