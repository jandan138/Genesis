# Local Genesis Video Render Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Create a global Codex skill that forces video rendering to use the local Genesis source tree at `/home/zhuzihou/dev/Genesis` on this WSL machine, with hard checks that reject any `site-packages` Genesis import.

**Architecture:** The skill is implemented as a global skill folder under `~/.codex/skills/local-genesis-video-render/` plus two shell scripts. One script verifies the interpreter, import path, render backend, ffmpeg, and a real Genesis smoke test. The second script wraps target command execution so business repo code can run while Genesis still resolves to the local source tree.

**Tech Stack:** Markdown skill docs, Bash scripts, Python probes, Genesis local source tree, ffmpeg, WSL render path via `PYOPENGL_PLATFORM=osmesa`

---

### Task 1: Create Skill Scaffold

**Files:**
- Create: `/home/zhuzihou/.codex/skills/local-genesis-video-render/SKILL.md`
- Create: `/home/zhuzihou/.codex/skills/local-genesis-video-render/agents/openai.yaml`
- Create: `/home/zhuzihou/.codex/skills/local-genesis-video-render/scripts/verify_local_genesis_render_env.sh`
- Create: `/home/zhuzihou/.codex/skills/local-genesis-video-render/scripts/run_with_local_genesis_render.sh`
- Test: `/home/zhuzihou/.codex/skills/local-genesis-video-render/`

- [ ] **Step 1: Create the directory structure**

Run:

```bash
mkdir -p /home/zhuzihou/.codex/skills/local-genesis-video-render/agents
mkdir -p /home/zhuzihou/.codex/skills/local-genesis-video-render/scripts
```

Expected: both directories exist.

- [ ] **Step 2: Verify the scaffold exists**

Run:

```bash
find /home/zhuzihou/.codex/skills/local-genesis-video-render -maxdepth 2 -type d | sort
```

Expected output includes:

```text
/home/zhuzihou/.codex/skills/local-genesis-video-render
/home/zhuzihou/.codex/skills/local-genesis-video-render/agents
/home/zhuzihou/.codex/skills/local-genesis-video-render/scripts
```

- [ ] **Step 3: Commit the empty scaffold**

Run:

```bash
git status --short /home/zhuzihou/.codex/skills/local-genesis-video-render 2>/dev/null || true
```

Expected: the path exists locally. Do not commit yet if the skill directory is outside the current repo.

### Task 2: Implement Verification Script

**Files:**
- Modify: `/home/zhuzihou/.codex/skills/local-genesis-video-render/scripts/verify_local_genesis_render_env.sh`
- Test: `/home/zhuzihou/.codex/skills/local-genesis-video-render/scripts/verify_local_genesis_render_env.sh`

- [ ] **Step 1: Write the verification script**

Write this file:

```bash
#!/usr/bin/env bash
set -euo pipefail

GENESIS_ROOT="/home/zhuzihou/dev/Genesis"
GENESIS_PYTHON="$GENESIS_ROOT/.venv/bin/python"
EXPECTED_GENESIS_INIT="$GENESIS_ROOT/genesis/__init__.py"
SMOKE_OUT_DEFAULT="/tmp/local-genesis-render-smoke"
SMOKE_OUT="${SMOKE_OUT:-$SMOKE_OUT_DEFAULT}"
RUN_VIDEO_SMOKE="${RUN_VIDEO_SMOKE:-1}"

fail() {
  local code="$1"
  shift
  echo "FAILED: ${code}"
  printf '%s\n' "$@"
  exit 1
}

echo "== Local Genesis Render Environment Verification =="
echo "GENESIS_ROOT=$GENESIS_ROOT"
echo "GENESIS_PYTHON=$GENESIS_PYTHON"

[[ -x "$GENESIS_PYTHON" ]] || fail "python-env-mismatch" \
  "Missing or non-executable interpreter: $GENESIS_PYTHON" \
  "Next action: create or repair /home/zhuzihou/dev/Genesis/.venv."

export PYOPENGL_PLATFORM="${PYOPENGL_PLATFORM:-osmesa}"
echo "PYOPENGL_PLATFORM=$PYOPENGL_PLATFORM"

WHICH_PYTHON="$("$GENESIS_PYTHON" - <<'PY'
import sys
print(sys.executable)
PY
)"

echo "python_executable=$WHICH_PYTHON"
[[ "$WHICH_PYTHON" == "$GENESIS_PYTHON" ]] || fail "python-env-mismatch" \
  "Resolved executable: $WHICH_PYTHON" \
  "Expected: $GENESIS_PYTHON" \
  "Next action: invoke the Genesis repo interpreter directly."

IMPORT_REPORT="$("$GENESIS_PYTHON" - <<'PY'
import json
import os
import sys
import genesis

report = {
    "python": sys.executable,
    "genesis_file": genesis.__file__,
    "sys_path_head": sys.path[:8],
    "pyopengl_platform": os.environ.get("PYOPENGL_PLATFORM"),
}
print(json.dumps(report))
PY
)"

echo "import_report=$IMPORT_REPORT"

GENESIS_FILE="$("$GENESIS_PYTHON" - <<'PY'
import genesis
print(genesis.__file__)
PY
)"

[[ "$GENESIS_FILE" == "$EXPECTED_GENESIS_INIT" ]] || fail "genesis-import-mismatch" \
  "Resolved genesis.__file__: $GENESIS_FILE" \
  "Expected: $EXPECTED_GENESIS_INIT" \
  "Next action: remove conflicting repo environments or path overrides before rendering."

if [[ "$RUN_VIDEO_SMOKE" == "1" ]]; then
  command -v ffmpeg >/dev/null 2>&1 || fail "ffmpeg-missing" \
    "ffmpeg not found on PATH." \
    "Next action: install ffmpeg before exporting mp4."
fi

mkdir -p "$SMOKE_OUT"

"$GENESIS_PYTHON" - <<'PY' || exit_code=$?
import os
from pathlib import Path

os.environ.setdefault("PYOPENGL_PLATFORM", "osmesa")

import genesis as gs

out_dir = Path(os.environ["SMOKE_OUT"])
out_dir.mkdir(parents=True, exist_ok=True)
video_path = out_dir / "smoke.mp4"

gs.init(backend=gs.cpu)
scene = gs.Scene(show_viewer=False, show_FPS=False)
scene.add_entity(morph=gs.morphs.Plane())
scene.add_entity(
    morph=gs.morphs.Box(size=(0.1, 0.1, 0.1), pos=(0.0, 0.0, 0.2))
)
cam = scene.add_camera(
    res=(160, 120),
    pos=(1.2, 1.2, 0.8),
    lookat=(0.0, 0.0, 0.1),
    GUI=False,
)
scene.build()

if os.environ.get("RUN_VIDEO_SMOKE", "1") == "1":
    cam.start_recording()
    for _ in range(5):
        scene.step()
        cam.render(rgb=True, depth=False, segmentation=False, normal=False)
    cam.stop_recording(save_to_filename=video_path, fps=20)
    assert video_path.exists() and video_path.stat().st_size > 0
else:
    rgb = cam.render(rgb=True, depth=False, segmentation=False, normal=False)[0]
    assert rgb is not None

print(f"SMOKE_VIDEO={video_path}")
gs.destroy()
PY

if [[ "${exit_code:-0}" -ne 0 ]]; then
  fail "local-render-smoke-test-failed" \
    "Smoke test exited with code ${exit_code:-0}." \
    "Next action: inspect Genesis render backend, ffmpeg, or local source changes."
fi

echo "OK: local Genesis render environment verified."
```

- [ ] **Step 2: Make the script executable**

Run:

```bash
chmod +x /home/zhuzihou/.codex/skills/local-genesis-video-render/scripts/verify_local_genesis_render_env.sh
```

Expected: file is executable.

- [ ] **Step 3: Run the script to verify it passes in the happy path**

Run:

```bash
SMOKE_OUT=/tmp/local-genesis-render-smoke \
RUN_VIDEO_SMOKE=1 \
/home/zhuzihou/.codex/skills/local-genesis-video-render/scripts/verify_local_genesis_render_env.sh
```

Expected:

```text
OK: local Genesis render environment verified.
```

and `/tmp/local-genesis-render-smoke/smoke.mp4` exists and is non-empty.

### Task 3: Implement Controlled Execution Wrapper

**Files:**
- Modify: `/home/zhuzihou/.codex/skills/local-genesis-video-render/scripts/run_with_local_genesis_render.sh`
- Test: `/home/zhuzihou/.codex/skills/local-genesis-video-render/scripts/run_with_local_genesis_render.sh`

- [ ] **Step 1: Write the execution wrapper**

Write this file:

```bash
#!/usr/bin/env bash
set -euo pipefail

VERIFY_SCRIPT="/home/zhuzihou/.codex/skills/local-genesis-video-render/scripts/verify_local_genesis_render_env.sh"
GENESIS_PYTHON="/home/zhuzihou/dev/Genesis/.venv/bin/python"

if [[ $# -lt 2 ]]; then
  echo "Usage: run_with_local_genesis_render.sh <repo-root> <python-script> [script-args...]"
  exit 2
fi

REPO_ROOT="$1"
shift
SCRIPT_PATH="$1"
shift

[[ -d "$REPO_ROOT" ]] || { echo "FAILED: target-script-not-found"; echo "Missing repo root: $REPO_ROOT"; exit 1; }
[[ -f "$SCRIPT_PATH" ]] || { echo "FAILED: target-script-not-found"; echo "Missing script: $SCRIPT_PATH"; exit 1; }

export PYOPENGL_PLATFORM="${PYOPENGL_PLATFORM:-osmesa}"
export PYTHONPATH="$REPO_ROOT"

"$VERIFY_SCRIPT"

echo "== Executing target script with local Genesis =="
echo "repo_root=$REPO_ROOT"
echo "script_path=$SCRIPT_PATH"
echo "python=$GENESIS_PYTHON"
echo "PYTHONPATH=$PYTHONPATH"
echo "PYOPENGL_PLATFORM=$PYOPENGL_PLATFORM"

exec "$GENESIS_PYTHON" "$SCRIPT_PATH" "$@"
```

- [ ] **Step 2: Make the wrapper executable**

Run:

```bash
chmod +x /home/zhuzihou/.codex/skills/local-genesis-video-render/scripts/run_with_local_genesis_render.sh
```

Expected: file is executable.

- [ ] **Step 3: Verify argument validation fails correctly**

Run:

```bash
/home/zhuzihou/.codex/skills/local-genesis-video-render/scripts/run_with_local_genesis_render.sh
```

Expected: exit code `2` and a usage message.

- [ ] **Step 4: Verify a real target path is accepted**

Run:

```bash
/home/zhuzihou/.codex/skills/local-genesis-video-render/scripts/run_with_local_genesis_render.sh \
  /home/zhuzihou/dev/probe-then-act \
  /home/zhuzihou/dev/probe-then-act/pta/scripts/render_bowl_carry_onset_videos.py \
  --help
```

Expected: the wrapper prints verification evidence first, then runs the target script with the Genesis repo interpreter.

### Task 4: Write Skill Metadata and Instructions

**Files:**
- Modify: `/home/zhuzihou/.codex/skills/local-genesis-video-render/SKILL.md`
- Modify: `/home/zhuzihou/.codex/skills/local-genesis-video-render/agents/openai.yaml`
- Test: `/home/zhuzihou/.codex/skills/local-genesis-video-render/SKILL.md`

- [ ] **Step 1: Write `SKILL.md`**

Write this file:

````markdown
---
name: local-genesis-video-render
description: Use when rendering images or videos with Genesis on this WSL machine and you must guarantee imports resolve to /home/zhuzihou/dev/Genesis instead of any site-packages Genesis installation.
---

# Local Genesis Video Render

## Overview

This skill is a gatekeeper for video rendering with the local Genesis source tree on this machine.

Use it when the task must render with `/home/zhuzihou/dev/Genesis` and must not silently fall back to any packaged Genesis from another repository virtual environment.

## Hard Rules

- Only use `/home/zhuzihou/dev/Genesis/.venv/bin/python`.
- `genesis.__file__` must equal `/home/zhuzihou/dev/Genesis/genesis/__init__.py`.
- Default to `PYOPENGL_PLATFORM=osmesa` on this WSL machine.
- Do not treat `python -m py_compile` as runtime proof.
- Do not continue after a failed verification gate.

## Required Workflow

1. Run `/home/zhuzihou/.codex/skills/local-genesis-video-render/scripts/verify_local_genesis_render_env.sh`.
2. Read its evidence:
   - interpreter path
   - `genesis.__file__`
   - `sys.path` head
   - render backend
   - smoke test result
3. If verification fails, stop and report the failure category.
4. If verification passes and a target repo script must run, use:

```bash
/home/zhuzihou/.codex/skills/local-genesis-video-render/scripts/run_with_local_genesis_render.sh \
  <repo-root> <python-script> [script-args...]
```

## Failure Categories

- `FAILED: python-env-mismatch`
- `FAILED: genesis-import-mismatch`
- `FAILED: render-backend-mismatch`
- `FAILED: ffmpeg-missing`
- `FAILED: local-render-smoke-test-failed`
- `FAILED: target-script-not-found`
- `FAILED: target-script-relies-on-nonlocal-genesis`

## Success Evidence

On success, report:

- interpreter path
- `genesis.__file__`
- selected render backend
- smoke test result
- final executed command
- output video path when applicable
```
````

- [ ] **Step 2: Write `agents/openai.yaml`**

Write this file:

```yaml
display_name: Local Genesis Video Render
short_description: Verify and run video rendering with the local /home/zhuzihou/dev/Genesis source tree on this WSL machine.
default_prompt: Verify that Genesis rendering uses /home/zhuzihou/dev/Genesis, run the smoke test, and only then execute the target render command.
```

- [ ] **Step 3: Validate skill text for trigger accuracy**

Run:

```bash
sed -n '1,220p' /home/zhuzihou/.codex/skills/local-genesis-video-render/SKILL.md
```

Expected:

- description only states when to use the skill
- hard rules match the spec
- workflow references the two scripts and the stop-on-failure behavior

### Task 5: Validate the Skill Against Real Scenarios

**Files:**
- Test: `/home/zhuzihou/.codex/skills/local-genesis-video-render/scripts/verify_local_genesis_render_env.sh`
- Test: `/home/zhuzihou/.codex/skills/local-genesis-video-render/scripts/run_with_local_genesis_render.sh`

- [ ] **Step 1: Validate the success path**

Run:

```bash
SMOKE_OUT=/tmp/local-genesis-render-smoke \
RUN_VIDEO_SMOKE=1 \
/home/zhuzihou/.codex/skills/local-genesis-video-render/scripts/verify_local_genesis_render_env.sh
```

Expected: verification succeeds and creates a smoke mp4.

- [ ] **Step 2: Validate the mismatch detection path**

Run:

```bash
source /home/zhuzihou/dev/isaacsim-agent/.venv/bin/activate
cd /home/zhuzihou/dev/probe-then-act
python - <<'PY'
import genesis
print(genesis.__file__)
PY
```

Expected:

```text
/home/zhuzihou/dev/isaacsim-agent/.venv/lib/python3.10/site-packages/genesis/__init__.py
```

This is the baseline bad state the skill is meant to prevent.

- [ ] **Step 3: Validate the controlled wrapper on the real repo**

Run:

```bash
/home/zhuzihou/.codex/skills/local-genesis-video-render/scripts/run_with_local_genesis_render.sh \
  /home/zhuzihou/dev/probe-then-act \
  /home/zhuzihou/dev/probe-then-act/pta/scripts/render_bowl_carry_onset_videos.py \
  --help
```

Expected:

- verification runs first
- the wrapper uses `/home/zhuzihou/dev/Genesis/.venv/bin/python`
- the command executes in a way that preserves the local Genesis import target

- [ ] **Step 4: Record the final evidence**

Run:

```bash
/home/zhuzihou/dev/Genesis/.venv/bin/python - <<'PY'
import genesis
print(genesis.__file__)
PY
```

Expected:

```text
/home/zhuzihou/dev/Genesis/genesis/__init__.py
```

- [ ] **Step 5: Finish without repo commit**

Run:

```bash
ls -la /home/zhuzihou/.codex/skills/local-genesis-video-render
```

Expected: the skill exists fully in the global skill directory. Do not create a repo commit for the global skill directory.

## Spec Coverage Check

- The skill name, location, and machine-specific scope are covered by Tasks 1 and 4.
- The hard environment and import gates are covered by Task 2.
- The controlled target command execution is covered by Task 3.
- The stop-on-failure workflow and evidence requirements are covered by Task 4.
- The three validation scenarios from the spec are covered by Task 5.

## Placeholder Scan

- No `TBD`, `TODO`, or vague “handle appropriately” language remains.
- Every code-writing step includes concrete content.
- Every validation step includes an exact command and expected result.

## Type and Naming Consistency

- Skill name is consistently `local-genesis-video-render`.
- Verification script name is consistently `verify_local_genesis_render_env.sh`.
- Wrapper script name is consistently `run_with_local_genesis_render.sh`.
- Required Genesis import target is consistently `/home/zhuzihou/dev/Genesis/genesis/__init__.py`.
