# Joystick-task

Target tracking task using a joystick, with 30° clockwise visuomotor rotation.

## Setup and execution

Install the experiment libraries and run from the repository root:

```bash
python -m pip install -r requirements-experiment.txt
python Experiment/main.py
```

A joystick with axes 0 and 1 is required. Coordinates are based on a 1920 × 1080 display.
Enter a new subject/session ID at startup. Existing run files are never overwritten.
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

Run data is saved as `Experiment/exp_result/<subject>/behavior_data_1.pkl` through
`behavior_data_4.pkl`. Task samples include cursor, target, unrotated speed-scaled
joystick input, hit, and time from the start trigger. Schedule, block onset times,
rotation settings, and elapsed duration are also recorded.

Existing participant data, training outputs, and local environments are excluded
from this repository. See `실행_라이브러리_및_안내.txt` for Korean instructions.

## Validation

Timing simulation verified four 610-second runs with the requested block orders.
Rotation checks verified direction, preserved movement magnitude, and unrotated
joystick logging. Physical display and joystick operation still require validation.

Every task starts with the cursor and target center at the actual screen center.
Trajectories are translated relative to their first sample; original files are unchanged.
