"""Four independently triggered joystick runs (610 seconds each)."""
import time
from pathlib import Path

import numpy as np
import pygame as G

from util.exp_func import Screen, Text, Target, Cursor, Joystick, flip
from util.result_writer import ResultWriter

ROOT = Path(__file__).resolve().parents[1]
N_RUNS = 4
FIXATION_SECONDS = 10
BLOCK_SECONDS = 15
N_CYCLES = 20
FPS = 60
PERTURBATION_DEGREES = 30.0  # Positive = clockwise on screen; all four runs.



def run_schedule(run_number):
    if run_number not in range(1, N_RUNS + 1):
        raise ValueError('Run must be between 1 and 4')
    order = ('task', 'rest') if run_number <= 2 else ('rest', 'task')
    return [('fixation', FIXATION_SECONDS, None)] + [
        (phase, BLOCK_SECONDS, cycle)
        for cycle in range(N_CYCLES) for phase in order
    ]


def poll_events():
    events = G.event.get()
    if any(e.type == G.QUIT or
           (e.type == G.KEYDOWN and e.key in (G.K_ESCAPE, G.K_q))
           for e in events):
        raise SystemExit
    return events


def wait_for_start(screen, font, run_number, clock):
    # Discard triggers received during the preceding run or while saving.
    G.event.clear()
    released = not G.key.get_pressed()[G.K_s]
    message = (f'Ready - Run {run_number}/4 - Press s' if run_number <= N_RUNS
               else 'Ready - All 4 runs complete - Press q to quit')
    while True:
        screen.overwrite()
        label = font.render(message, True, (180, 180, 180))
        screen.screen.blit(label, label.get_rect(center=screen.screen.get_rect().center))
        flip()
        for event in poll_events():
            if event.type == G.KEYUP and event.key == G.K_s:
                released = True
            if (event.type == G.KEYDOWN and event.key == G.K_s
                    and released and run_number <= N_RUNS):
                return time.perf_counter()
        clock.tick(FPS)


def execute_run(screen, paths, joystick, run_number, start, clock, writer=None):
    record = {key: [] for key in ('cursor', 'target', 'joystick', 'hit', 'time', 'cycle', 'path_id')}
    record.update(status="running", schema_version=2, run=run_number, schedule=run_schedule(run_number), blocks=[],
                  perturbation_degrees=PERTURBATION_DEGREES,
                  perturbation_direction="clockwise", joystick_values="unrotated, speed-scaled")
    offset = 0
    previous_block = None
    try:
        for phase, duration, cycle in run_schedule(run_number):
            phase_start = start + offset
            deadline = phase_start + duration
            record['blocks'].append({'phase': phase, 'cycle': cycle,
                                     'planned_onset': offset, 'planned_duration': duration,
                                     'completed': False,
                                     'observed_onset': time.perf_counter() - start})
            block = record['blocks'][-1]
            if phase == 'task':
                size = screen.screen.get_size()
                target = Target(screen_size=size)
                cursor = Cursor(perturbation_degrees=PERTURBATION_DEGREES, screen_size=size)
                # Path coordinates describe the target rectangle's top-left corner.
                # Translate each trajectory so its first target center is screen center.
                path = np.asarray(paths[cycle], dtype=float).copy()
                path += np.asarray(target.rect.topleft) - path[0]
                first_frame = True
            while time.perf_counter() < deadline:
                poll_events()
                screen.overwrite()
                if phase == 'task':
                    # Index by time so dropped frames do not lengthen a block.
                    idx = min(int(max(0, time.perf_counter() - phase_start) * len(path) / BLOCK_SECONDS), len(path) - 1)
                    if first_frame:
                        idx = 0
                        x, y, sx, sy = cursor.cur_x, cursor.cur_y, 0.0, 0.0
                        first_frame = False
                    else:
                        x, y, sx, sy = cursor.mode(screen, target, _joystick=joystick)
                    target.move(path=path, idx=idx)
                    hit = target.update(screen, x, y)
                    cursor.update(x, y, screen)
                else:
                    # Initial fixation and rest contain only a centered fixation cross.
                    cx, cy = screen.screen.get_rect().center
                    G.draw.line(screen.screen, (255, 255, 255), (cx - 10, cy), (cx + 10, cy), 3)
                    G.draw.line(screen.screen, (255, 255, 255), (cx, cy - 10), (cx, cy + 10), 3)
                flip()
                displayed_at = time.perf_counter() - start
                if 'display_onset' not in block:
                    block['display_onset'] = displayed_at
                    if previous_block is not None:
                        previous_block['display_offset'] = displayed_at
                    if writer is not None:
                        writer.checkpoint(record)
                if phase == 'task':
                    record['cursor'].append([x, y])
                    record['target'].append(list(target.get_pos()[:2]))
                    record['joystick'].append([sx, sy])
                    record['hit'].append([hit])
                    record['time'].append([displayed_at])
                    record['cycle'].append(cycle + 1)
                    record['path_id'].append(cycle + 1)
                    if writer is not None:
                        writer.sample(record, cycle, cycle + 1, target.rect.width / 2)
                clock.tick(FPS)
            block['completed'] = True
            previous_block = block
            if writer is not None:
                writer.checkpoint(record)
            offset += duration
        record['status'] = 'completed'
    except BaseException as exc:
        record['status'] = 'aborted'
        record['termination_reason'] = type(exc).__name__
        raise
    finally:
        # Clear task/rest immediately, including after early termination.
        screen.overwrite()
        flip()
        ended_at = time.perf_counter() - start
        for block in record['blocks']:
            if 'display_onset' in block and 'display_offset' not in block:
                block['display_offset'] = ended_at
        record['elapsed_seconds'] = ended_at
        if writer is not None:
            writer.checkpoint(record)
    return record


def main():
    subject = input('Please Enter the Subject ID : ').strip()
    if not subject or subject in ('.', '..') or any(c in subject for c in '/\\'):
        raise ValueError('Enter a non-empty subject ID without path separators')
    output = ROOT / 'Experiment' / 'exp_result' / subject
    output.mkdir(parents=True, exist_ok=True)
    # Refuse accidental overwriting before the experiment begins.
    if any(output.glob('behavior_data_*')) or any(output.glob('events_*')):
        raise FileExistsError('Existing run data found. Use a new subject/session ID.')
    paths = [np.load(ROOT / 'Path' / f'Path_{i}.npy') for i in range(1, 21)]
    if any(len(path) < 2 for path in paths):
        raise ValueError('Each trajectory must contain at least two samples')
    try:
        screen = Screen()
        G.mouse.set_visible(False)
        font = G.font.SysFont('Arial', 36)
        joystick = Joystick()
        clock = G.time.Clock()
        for run in range(1, N_RUNS + 1):
            writer = ResultWriter(output, run)
            try:
                start = wait_for_start(screen, font, run, clock)
                record = execute_run(screen, paths, joystick, run, start, clock, writer)
            finally:
                writer.close()
            print(f'Run {run} complete: {record["elapsed_seconds"]:.3f} s')
        wait_for_start(screen, font, N_RUNS + 1, clock)
    finally:
        G.quit()


if __name__ == '__main__':
    main()
