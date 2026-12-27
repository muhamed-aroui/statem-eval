# StateM run summary

| Task | Vanilla passes | StateM passes | gate blocked | stop blocked | command rejected | mean prompt tokens (V / S) | mean output tokens (V / S) | mean cost (V / S) | first-prompt overhead |
|---|---|---|---|---|---|---|---|---|---|
| cancel-async-tasks | 1/5 | 3/5 | 0 | 0 | 0 | 128,138 / 368,601 | 6,018 / 8,693 | $0.063 / $0.112 | 520 |
| db-wal-recovery | 0/5 | 0/5 | 0 | 0 | 0 | 936,993 / 1,518,235 | 18,814 / 21,266 | $0.240 / $0.327 | 523 |
| sanitize-git-repo | 1/5 | 1/5 | 0 | 0 | 0 | 527,038 / 1,388,579 | 5,837 / 11,716 | $0.129 / $0.272 | 523 |

## Every intervention

None.
