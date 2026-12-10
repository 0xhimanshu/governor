# Contributing to Governor

Thanks for helping make Governor sharper. This project is small on purpose:
every change should help users save context, avoid noisy tool output, or reduce
retry waste — in Claude Code or any supported AI coding agent.

## What Good Contributions Look Like

- Clear user value: fewer tokens, cleaner context, safer compression, better
  telemetry, simpler install, or better docs.
- Small scope: focused changes are easier to review and less likely to break
  hooks.
- Honest numbers: benchmark claims must include the prompt set, model, command,
  and raw result file when possible.
- Professional tone: no novelty dialects, hype, or vague marketing claims.
- Low friction: default behavior should guide, not nag. Strict behavior belongs
  behind explicit commands or config.

## Before You Start

1. Check existing issues or open one describing the problem.
2. Keep the change narrow. Avoid unrelated formatting, renames, or rewrites.
3. For behavior changes, describe the user workflow before touching code.

## Local Setup

Clone the repository, then run Governor directly as a local Claude Code plugin:

```bash
gh repo clone 0xhimanshu/governor
cd governor
claude --plugin-dir .
```

For local install testing:

```bash
bash install.sh --force
```

For multi-agent skill testing:

```bash
bash install.sh --project /path/to/project --agents all
```

## Test Checklist

Run the checks that match your change:

```bash
python3 -m unittest discover -s tests
python3 -m py_compile scripts/*.py
bash -n install.sh
python3 scripts/compare_benchmarks.py benchmarks/run-sheet.csv
```

For any change to tool-output filtering, run both benchmark suites and compare
against the previous revision rather than reading the numbers cold:

```bash
python3 scripts/run_tool_filter_benchmarks.py
python3 scripts/run_benchmark.py
```

Do not run them with `GOVERNOR_FULL=1` set in the environment. The harness
shells out to the hook, the hook honours that variable, and every case will
report as unfiltered.

If you have the Claude CLI authenticated, also run:

```bash
claude plugin validate .
```

For compression changes, test at least one small markdown file and confirm:

- a timestamped backup is created
- protected spans remain intact
- low-savings output is rejected unless explicitly allowed
- recovery restores safe content when validation fails
- the final report includes before/after token estimates

`tests/test_tool_filter.py` covers the filter decisions. Add a case there for
any change to when output is compacted; `test_every_candidate_branch_respects_unique_content`
is the invariant that keeps the content gate in one place.

For hook changes, confirm:

- hooks fail quietly when input JSON is missing or incomplete
- `/governor:mode off` disables compact response guidance
- `/governor:mode on` re-enables it
- plain language ("turn off governor") still switches modes
- `/governor:mode full` and `GOVERNOR_FULL=1` both allow the next Bash command
  to return full output
- tool summaries keep the first relevant failure, file/line hints, and useful
  tail lines

For agent rule file changes (Cursor, Windsurf, Cline, Codex CLI, Gemini CLI, Hermes, DeepSeek):

- the self-filtering protocol matches Governor's: >40% duplicate lines =
  compress, unique content = pass through, threshold ~4000 tokens
- test with the target agent before submitting when possible
- keep the rule file concise — it loads into the agent's context every session
- preserve the "always keep" signal list (errors, paths, line numbers, stack
  traces, exit codes, test names)

## Benchmark Contributions

Use `benchmarks/run-sheet.csv` for comparison runs. Good benchmark submissions
include:

- the exact prompt or task
- model name
- condition: `control`, `caveman`, `governor-hooks`,
  `governor-compressed`, or `governor-strict`
- output tokens, context growth, blocked tool-output tokens, failures,
  compactions, and wall time where available
- short notes about anything unusual

Do not present one benchmark as universal proof. Governor should report measured
savings, not fixed magic percentages.

## Pull Request Guidelines

Please include:

- what changed
- why it helps users
- how you tested it
- benchmark data for performance or compression claims
- screenshots only when changing README visuals or public docs

Avoid:

- broad generated rewrites
- drive-by formatting
- hidden behavior changes in docs-only PRs
- claims that are not measured
- changes that make every prompt feel like a planning ceremony

## Code Quality

Governor should feel like a careful local tool:

- prefer deterministic local logic over model calls when possible
- keep model calls reserved for semantic compression, planning, or drift review
- keep hooks fast and defensive
- store local telemetry only under the plugin data directory
- do not leak file contents, logs, or telemetry to external services
- restore backups instead of accepting unsafe compression output

## Security and Privacy

Governor may process memory files, prompts, tool output, and local telemetry.
Treat those as sensitive.

- Do not add network calls without a clear user-controlled reason.
- Do not upload benchmark logs containing secrets or private code.
- Do not compress files that contain secrets.
- Redact tokens, keys, customer names, and private repository paths in issues.

## License

By contributing, you agree that your contribution is released under the MIT
License used by this repository.
