# Joystick-task

Target tracking task using a joystick, with 30° clockwise visuomotor rotation.

## Setup and execution

Install the experiment libraries and run from the repository root:

```bash
python -m pip install -r requirements-experiment.txt
python Experiment/main.py
```

A joystick with axes 0 and 1 is required. Coordinates are based on a 1920 × 1080 display.
Enter a subject ID at startup. Existing run files are never overwritten.
If that ID already has results, a new `session_YYYYMMDD_HHMMSS_microseconds/`
folder is created underneath it; the selected path is printed in the terminal.
Use `requirements-experiment.txt` for this experiment. This repository contains
the experiment entry point, supporting utility, and the 20 required trajectories.

## Protocol

Each run waits for a fresh `s` keypress, then displays fixation alone for 10 seconds.

| Run | Repeated sequence | Repetitions | Planned duration |
| --- | --- | --- | --- |
| 1–2 | Task 15 s → Rest 15 s | 20 | 610 s |
| 3–4 | Rest 15 s → Task 15 s | 20 | 610 s |

Rest displays only fixation. Every run returns to the ready screen; after run 4,
no additional run can start. Press `q` or `Esc` to quit.

All task blocks apply 30° clockwise rotation to cursor movement. Change
`PERTURBATION_DEGREES` in `Experiment/main.py` to adjust it: zero disables rotation
and negative values rotate counterclockwise. Each complete original trajectory is
played over 15 seconds. Display timing is subject to frame and operating-system delays.

## Output

For each run, `Experiment/exp_result/<subject>/` contains:

- `behavior_data_<run>.pkl`: complete Python dictionary, including task samples,
  schedule, block timings, rotation settings, and status.
- `behavior_data_<run>.csv`: one row per task frame (UTF-8 BOM, Excel-compatible).
- `events_<run>.tsv`: one row per entered fixation/task/rest block.

CSV columns: `run`, `cycle`, `path_id`, `time_s`, `cursor_x`, `cursor_y`,
`target_x`, `target_y`, `target_center_x`, `target_center_y`, `joystick_x`,
`joystick_y`, `hit`, `perturbation_deg`. All times are seconds since the start
trigger, and positions are pixels (x rightward, y downward). Target x/y are the
rectangle top-left; target_center_x/y are its center. Joystick values are
unrotated inputs multiplied by speed 3.5, not raw axes. The first task frame has
zero recorded input. `hit` uses the existing target bounding rectangle test.
CSV cycle/path IDs and new per-sample pkl cycle/path IDs are 1–20. Legacy
`blocks[].cycle` and schedule cycle values remain 0–19 for compatibility.

TSV `onset` is measured immediately after the first display flip of a block.
`duration` runs until the next block's first flip, or the clearing flip at run
completion/abort. These are software timestamps, not photodiode-measured screen
onsets. `planned_onset`/`planned_duration` preserve the intended schedule;
`observed_onset` preserves code-entry timing. Other fields are `trial_type`,
`run`, `cycle`, `path_id`, `display_offset`, `completed`, and `run_status`.
Unavailable values are `n/a`. Rest/fixation have no path ID.

CSV rows are streamed and flushed at block boundaries. Pickle and events files
are atomically replaced in the background at block boundaries, with the latest
checkpoint skipped if the preceding write is still busy to avoid waiting for disk
I/O in the display loop. On normal completion or handled interruption (q/Esc,
window close, or Python exception), the final current-run data is saved and the
writer finishes before exit. Pkl `status` and TSV `run_status` distinguish
`running`, `completed`, and `aborted`; interrupted pkl files also record
`termination_reason`. Forced process termination or power loss can lose data
since the latest completed checkpoint. This is not an automatic resume feature.
Reusing a subject ID creates a new session folder instead of stopping the program.
Closing the Ready screen before the start trigger does not create result files.

Existing participant data, training outputs, and local environments are excluded
from this repository. See `실행_라이브러리_및_안내.txt` for Korean instructions.

## Validation

Timing simulation verified four 610-second runs with the requested block orders.
Rotation checks verified direction, preserved movement magnitude, and unrotated
joystick logging. Physical display and joystick operation still require validation.

Every task starts with the cursor and target center at the actual screen center.
Trajectories are translated relative to their first sample; original files are unchanged.

## Windows keyboard troubleshooting

`s` must be pressed in the fullscreen experiment Ready window. If necessary,
click that window or select it using Alt+Tab, then release and press `s` again.
If PowerShell displays `PS C:\...>` or typed s characters, the experiment window
does not have focus or the program has exited; rerun `python main.py` from
`Experiment/` (or `python Experiment/main.py` from the repository root).
Connecting another display alone does not forward PowerShell keyboard input to
the experiment. The program does not capture keys globally.

## License

This project is licensed under the MIT License.
