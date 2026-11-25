"""Incremental text output and atomic background pickle checkpoints."""
import csv
import os
import pickle
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BEHAVIOR_COLUMNS = [
    'run', 'cycle', 'path_id', 'time_s', 'cursor_x', 'cursor_y',
    'target_x', 'target_y', 'target_center_x', 'target_center_y',
    'joystick_x', 'joystick_y', 'hit', 'perturbation_deg',
]
EVENT_COLUMNS = [
    'onset', 'duration', 'trial_type', 'run', 'cycle', 'path_id',
    'planned_onset', 'planned_duration', 'observed_onset', 'display_offset',
    'completed', 'run_status',
]


class ResultWriter:
    def __init__(self, output, run):
        self.output = Path(output)
        self.run = run
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.pending = None
        # Do not create phantom results while waiting for the start trigger.
        self.behavior_file = None
        self.csv = None

    def _ensure_csv(self):
        if self.behavior_file is None:
            self.behavior_file = (self.output / f'behavior_data_{self.run}.csv').open(
                'x', newline='', encoding='utf-8-sig')
            self.csv = csv.writer(self.behavior_file)
            self.csv.writerow(BEHAVIOR_COLUMNS)

    def sample(self, record, cycle, path_id, target_radius):
        self._ensure_csv()
        x, y = record['cursor'][-1]
        tx, ty = record['target'][-1]
        sx, sy = record['joystick'][-1]
        self.csv.writerow([
            self.run, cycle + 1, path_id, record['time'][-1][0], x, y,
            tx, ty, tx + target_radius, ty + target_radius, sx, sy,
            record['hit'][-1][0], record['perturbation_degrees'],
        ])

    def flush(self):
        self._ensure_csv()
        self.behavior_file.flush()

    def checkpoint(self, record):
        self.flush()
        # A single writer prevents an older checkpoint replacing a newer one.
        if self.pending is not None:
            if not self.pending.done() and record['status'] == 'running':
                return  # Never wait for disk I/O in the stimulus loop.
            self.pending.result()
        snapshot = {
            key: ([dict(v) for v in value] if key == 'blocks' else list(value))
            if isinstance(value, list) else value
            for key, value in record.items()
        }
        self.pending = self.executor.submit(self._save_snapshot, snapshot)

    def _save_snapshot(self, record):
        path = self.output / f'behavior_data_{self.run}.pkl'
        temp = path.with_suffix('.pkl.tmp')
        with temp.open('wb') as stream:
            pickle.dump(record, stream, protocol=pickle.HIGHEST_PROTOCOL)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
        events = self.output / f'events_{self.run}.tsv'
        temp = events.with_suffix('.tsv.tmp')
        with temp.open('w', newline='', encoding='utf-8') as stream:
            writer = csv.writer(stream, delimiter='\t')
            writer.writerow(EVENT_COLUMNS)
            for block in record['blocks']:
                onset = block.get('display_onset')
                end = block.get('display_offset')
                duration = end - onset if onset is not None and end is not None else 'n/a'
                cycle = block['cycle']
                writer.writerow([
                    onset if onset is not None else 'n/a', duration, block['phase'],
                    self.run, cycle + 1 if cycle is not None else 'n/a',
                    cycle + 1 if block['phase'] == 'task' else 'n/a',
                    block['planned_onset'], block['planned_duration'],
                    block['observed_onset'], end if end is not None else 'n/a',
                    int(block.get('completed', False)), record['status'],
                ])
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, events)

    def close(self):
        try:
            if self.pending is not None:
                self.pending.result()
        finally:
            self.executor.shutdown(wait=True)
            if self.behavior_file is not None:
                self.behavior_file.close()
