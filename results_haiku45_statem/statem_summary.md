# StateM run summary

| Task | Vanilla passes | StateM passes | gate blocked | stop blocked | command rejected | mean prompt tokens (V / S) | mean output tokens (V / S) | mean cost (V / S) | first-prompt overhead |
|---|---|---|---|---|---|---|---|---|---|
| cancel-async-tasks | 1/5 | 1/5 | 0 | 0 | 0 | 128,138 / 806,892 | 6,018 / 15,466 | $0.063 / $0.207 | 308 |
| db-wal-recovery | 0/5 | 0/5 | 0 | 0 | 1 | 936,993 / 2,132,927 | 18,814 / 24,524 | $0.240 / $0.417 | 308 |
| sanitize-git-repo | 1/5 | 0/4 | 0 | 0 | 0 | 527,038 / 1,192,759 | 5,837 / 13,021 | $0.129 / $0.243 | 302 |

## Every intervention

- `db-wal-recovery__statem__s0` (fail) at 271.2 s, step 85: **command_rejected** in `repair`. Exit code 2 usage: statem ls [-h] [--state-dir STATE_DIR] [--run-id RUN_ID] [--agent-id AGENT_ID] [--agent-role AGENT_ROLE] [--yes] [--json] node statem ls: error: the following arguments are required: node
