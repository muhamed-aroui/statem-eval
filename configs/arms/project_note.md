## Project files
Durable project files for this run (for example `progress.md`, plans and notes) belong in the project directory
`{PROJECT}`, which exists inside the task environment. `{PROJECT}/progress.md` is the run's progress file. Keep these
notes out of the task's own directories. StateM runs on the controller and can see only files under `{PROJECT}`,
so any StateM file check or dynamic-check file must use an absolute path inside that directory.
