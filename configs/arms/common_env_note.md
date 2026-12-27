## Environment notes
- You are operating a Linux task environment through the Bash tool. Every Bash command runs in a new shell session inside that environment, starting in `{WORKDIR}`. Shell state (`cd`, exported variables) does not persist between commands, so use absolute paths.
- A command that leaves a background process attached to its output will hang; redirect output (e.g. `nohup cmd > /tmp/log 2>&1 &`) when starting long-running processes.
- Work autonomously; no human will answer questions. When you stop, your work will be graded automatically on the final state of the environment.
