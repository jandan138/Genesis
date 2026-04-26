# Local Genesis Video Render Skill Design

## Summary

Create a global Codex skill named `local-genesis-video-render` that guarantees video rendering uses the local Genesis source tree at `/home/zhuzihou/dev/Genesis`, not any `site-packages` Genesis installation from another repository virtual environment.

The skill targets this specific WSL machine and prefers practical reliability over full environment isolation. It reuses `/home/zhuzihou/dev/Genesis/.venv`, but wraps that reuse in strict verification gates so the agent cannot accidentally render with the wrong Genesis import path or an unstable render backend.

## Problem

The current workflow is easy to misread:

- `python -m py_compile ...` only checks syntax and does not prove `import genesis` works.
- Running scripts from other repositories can silently import `genesis` from their active virtual environment's `site-packages`.
- On this WSL setup, video rendering is sensitive to OpenGL backend selection and should default to `PYOPENGL_PLATFORM=osmesa` for stability.

The skill must remove ambiguity and enforce evidence before execution.

## Goals

- Guarantee that runtime imports resolve to `/home/zhuzihou/dev/Genesis/genesis/__init__.py`.
- Guarantee the Python interpreter comes from `/home/zhuzihou/dev/Genesis/.venv`.
- Default to a stable WSL render path for video export.
- Run a real Genesis render smoke test before any user target script.
- Provide crisp failure categories with concrete evidence and next actions.

## Non-Goals

- Support arbitrary Genesis installations or arbitrary machine layouts.
- Create a fresh temporary virtual environment on every run.
- Automatically fix every rendering bug in Genesis or every bug in the target script.
- Act as a generic Python environment manager.

## Chosen Approach

Reuse `/home/zhuzihou/dev/Genesis/.venv` as the only allowed execution environment, but add strict guardrails:

1. Explicitly activate the Genesis venv.
2. Verify the interpreter path.
3. Verify `genesis.__file__`.
4. Verify relevant `sys.path` entries.
5. Force `PYOPENGL_PLATFORM=osmesa` by default on WSL.
6. Verify `ffmpeg`.
7. Run a minimal render or record smoke test.
8. Only then run the user target command.

This approach is chosen over creating a temporary venv because it is faster, more likely to work with the existing heavy Genesis dependencies, and better aligned with the user's actual workflow on this machine.

## Skill Scope

The skill is global and machine-specific.

- Skill name: `local-genesis-video-render`
- Install location: `~/.codex/skills/local-genesis-video-render/`
- Primary use case:
  - Render images or videos with Genesis on this WSL machine
  - Ensure imports use `/home/zhuzihou/dev/Genesis`
  - Avoid silently using another repo's packaged Genesis

## Required Paths

- Genesis repo root: `/home/zhuzihou/dev/Genesis`
- Allowed Python interpreter: `/home/zhuzihou/dev/Genesis/.venv/bin/python`
- Required Genesis import target: `/home/zhuzihou/dev/Genesis/genesis/__init__.py`

## User-Facing Contract

When triggered, the skill must behave like a gatekeeper, not a best-effort helper.

It must:

- prove the selected interpreter is the Genesis repo venv
- prove the imported Genesis module is the local source tree
- prove the render stack can render at least a minimal scene
- only then run the requested command or script

It must not:

- rely on `py_compile` as runtime proof
- continue after a failed gate
- silently tolerate a `site-packages/genesis` import

## Workflow

### Phase 1: Environment Gate

The skill must verify:

- `/home/zhuzihou/dev/Genesis/.venv/bin/python` exists and is executable
- `which python` matches the Genesis repo interpreter after activation
- `python --version` is printed for evidence

If any check fails, stop immediately.

### Phase 2: Genesis Import Gate

Run a small Python probe that prints:

- `genesis.__file__`
- the first few `sys.path` entries

The skill may continue only if:

- `genesis.__file__ == /home/zhuzihou/dev/Genesis/genesis/__init__.py`

If import resolves anywhere under `site-packages/genesis`, stop immediately.

### Phase 3: Render Backend Gate

For this WSL machine, default to:

- `PYOPENGL_PLATFORM=osmesa`

The skill should print the selected backend and the active environment variable values relevant to rendering.

### Phase 4: Tooling Gate

Check:

- `ffmpeg` is available if the task needs mp4 export

If not available, stop with a specific failure code.

### Phase 5: Genesis Smoke Test

Run a real Genesis smoke test using the verified interpreter and local import:

- initialize Genesis
- construct a minimal scene
- add a camera
- render at least one frame
- optionally record a tiny mp4 when relevant

This is the proof that local-source Genesis rendering works now, not merely that imports succeed.

### Phase 6: Target Execution

Only after all prior gates pass, execute the requested target script or command with:

- the Genesis repo interpreter
- `PYOPENGL_PLATFORM=osmesa`
- only the minimum extra path wiring needed for the business repo, such as its project root on `PYTHONPATH`

The target command must not be allowed to reintroduce another Genesis installation ahead of the local source tree.

## Failure Taxonomy

The skill should emit short stable failure categories:

- `FAILED: python-env-mismatch`
- `FAILED: genesis-import-mismatch`
- `FAILED: render-backend-mismatch`
- `FAILED: ffmpeg-missing`
- `FAILED: local-render-smoke-test-failed`
- `FAILED: target-script-not-found`
- `FAILED: target-script-relies-on-nonlocal-genesis`

Every failure message must include:

- direct evidence
- the precise next action

## Success Output

On success, the skill should print enough evidence to prove correctness:

- interpreter path
- `genesis.__file__`
- selected render backend
- smoke test result
- final executed command
- output video path if generated

## File Structure

The skill should contain:

```text
~/.codex/skills/local-genesis-video-render/
├── SKILL.md
├── agents/
│   └── openai.yaml
└── scripts/
    ├── verify_local_genesis_render_env.sh
    └── run_with_local_genesis_render.sh
```

## File Responsibilities

### `SKILL.md`

Contains:

- trigger conditions
- machine-specific constraints
- required paths
- hard stop rules
- high-level workflow

It should stay concise and avoid embedding long shell logic inline.

### `scripts/verify_local_genesis_render_env.sh`

Contains the hard checks and smoke test logic.

It should verify:

- interpreter path
- import path
- render environment variables
- ffmpeg availability
- minimal render viability

It should not run the user's large business task.

### `scripts/run_with_local_genesis_render.sh`

Contains the controlled execution wrapper for the user target command after verification passes.

## Trigger Conditions

The skill should trigger on requests like:

- use local-source Genesis to render video
- make sure Genesis comes from `/home/zhuzihou/dev/Genesis`
- do not use `site-packages` Genesis
- verify this script uses local Genesis before rendering
- render mp4 with local Genesis on this WSL machine

## Risks and Mitigations

### Risk: Dirty shared venv

Mitigation:

- verify interpreter path every run
- verify import path every run
- never treat activation alone as proof

### Risk: Another repo overrides imports

Mitigation:

- check `genesis.__file__`
- inspect early `sys.path`
- fail hard if import target is wrong

### Risk: WSL render backend instability

Mitigation:

- default to `PYOPENGL_PLATFORM=osmesa`
- require a real smoke test before target execution

### Risk: False confidence from syntax-only checks

Mitigation:

- explicitly forbid using `py_compile` as runtime proof

## Validation Plan

The skill will be considered ready when it demonstrates all three cases:

1. It rejects a mismatched Genesis import from another repo environment.
2. It proves local-source Genesis import and smoke-test rendering with `/home/zhuzihou/dev/Genesis/.venv`.
3. It successfully runs a real target script only after the gates pass.

## Spec Self-Review

Review checklist completed:

- No placeholders remain.
- Scope is intentionally machine-specific and bounded.
- Workflow and file structure are consistent.
- The stopping conditions are explicit.
