# Governor Tool Filter Benchmarks

Local deterministic v1.1 run. These cases test signal preservation, not just token reduction.

Live Claude CLI evaluator runs are optional and were not included in this snapshot because
the local Claude CLI auth currently returns `Invalid API key · Please run /login`.

| Case | Tool | Filtered | Expected | Raw tokens | Summary tokens | Blocked | Hook ms | Terms | Signal preserved |
|---|---|---|---|---:|---:|---:|---:|---:|---|
| noisy-pytest | Bash | yes | yes | 2773 | 987 | 64.4% | 69.2 | 3/3 | yes |
| burp-mcp-structured | mcp__burp__proxy_history | no | no | 3597 | - | 0.0% | 66.2 | 0/4 | yes |
| large-read-safety | Read | no | no | 7306 | - | 0.0% | 65.9 | 0/0 | yes |
