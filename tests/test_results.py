import csv
import os
import pickle
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch, MagicMock

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'Experiment'))
import numpy as np
import pygame as G
import main as experiment
from util.result_writer import ResultWriter


class ResultTests(unittest.TestCase):
    def simulate(self, output, run, abort_at=None):
        now = [0.0]
        class Clock:
            def tick(self, fps):
                now[0] += 1 / fps
        surface = G.Surface((1920, 1080))
        screen = SimpleNamespace(screen=surface, overwrite=lambda: surface.fill(0))
        joystick = SimpleNamespace(joystick=SimpleNamespace(get_axis=lambda axis: 0))
        paths = [np.array([[960., 540.], [1000., 570.]]) for _ in range(20)]
        def poll():
            if abort_at is not None and now[0] >= abort_at:
                raise SystemExit
            return []
        writer = ResultWriter(output, run)
        with patch.object(experiment.time, 'perf_counter', lambda: now[0]), \
             patch.object(experiment, 'poll_events', poll), \
             patch.object(experiment, 'flip', lambda: None):
            try:
                experiment.execute_run(screen, paths, joystick, run, 0, Clock(), writer)
            except SystemExit:
                if abort_at is None:
                    raise
            finally:
                writer.close()
        with (Path(output) / f'behavior_data_{run}.pkl').open('rb') as stream:
            record = pickle.load(stream)
        with (Path(output) / f'behavior_data_{run}.csv').open(encoding='utf-8-sig') as stream:
            rows = list(csv.DictReader(stream))
        with (Path(output) / f'events_{run}.tsv').open() as stream:
            events = list(csv.DictReader(stream, delimiter='\t'))
        return record, rows, events

    def test_complete_runs(self):
        for run in range(1, 5):
            with self.subTest(run=run), tempfile.TemporaryDirectory() as output:
                record, rows, events = self.simulate(output, run)
                self.assertEqual(record['status'], 'completed')
                self.assertAlmostEqual(record['elapsed_seconds'], 610, delta=1/60 + 1e-6)
                self.assertEqual(len(events), 41)
                self.assertEqual(len(rows), len(record['time']))
                self.assertEqual(set(record['cycle']), set(range(1, 21)))
                self.assertTrue(all(r['run_status'] == 'completed' for r in events))
                self.assertTrue(all(r['completed'] == '1' for r in events))
                self.assertEqual(events[1]['trial_type'], 'task' if run <= 2 else 'rest')
                self.assertAlmostEqual(sum(float(r['duration']) for r in events), 610, delta=.02)
                for i in (0, len(rows)//2, len(rows)-1):
                    row = rows[i]
                    self.assertEqual(float(row['time_s']), record['time'][i][0])
                    self.assertEqual(float(row['target_center_x']), record['target'][i][0] + 35)
                    self.assertEqual(int(row['cycle']), record['cycle'][i])
                    self.assertEqual(int(row['path_id']), record['path_id'][i])
                    self.assertEqual(float(row['perturbation_deg']), 30)

    def test_interruption_preserves_partial_data(self):
        for abort_at in (3, 20, 30):
            with self.subTest(abort_at=abort_at), tempfile.TemporaryDirectory() as output:
                record, rows, events = self.simulate(output, 1, abort_at)
                self.assertEqual(record['status'], 'aborted')
                self.assertEqual(record['termination_reason'], 'SystemExit')
                self.assertEqual(len(rows), len(record['time']))
                self.assertEqual(events[-1]['completed'], '0')
                self.assertTrue(all(r['run_status'] == 'aborted' for r in events))
                self.assertNotEqual(events[-1]['duration'], 'n/a')
                self.assertAlmostEqual(sum(float(r['duration']) for r in events),
                                       record['elapsed_seconds'], delta=.001)

    def test_existing_id_gets_new_session_without_overwrite(self):
        with tempfile.TemporaryDirectory() as root:
            first = experiment.session_output(root, '1111')
            original = first / 'behavior_data_1.csv'
            original.write_text('existing results')
            second = experiment.session_output(root, '1111')
            third = experiment.session_output(root, '1111')
            self.assertEqual(second.parent, first)
            self.assertNotEqual(second, third)
            self.assertEqual(original.read_text(), 'existing results')
            self.assertTrue(second.is_dir())

    def test_leaving_ready_does_not_create_results(self):
        with tempfile.TemporaryDirectory() as output:
            writer = ResultWriter(output, 1)
            writer.close()
            self.assertEqual(list(Path(output).iterdir()), [])

    def test_start_after_release_lost_outside_window(self):
        screen, font, clock = MagicMock(), MagicMock(), MagicMock()
        held, released = {G.K_s: True}, {G.K_s: False}
        start = SimpleNamespace(type=G.KEYDOWN, key=G.K_s)
        with patch.object(G.event, 'clear'), \
             patch.object(G.key, 'get_pressed', side_effect=[held, released]), \
             patch.object(G.key, 'get_focused', return_value=True), \
             patch.object(experiment, 'poll_events', side_effect=[[], [start]]), \
             patch.object(experiment, 'flip'):
            result = experiment.wait_for_start(screen, font, 1, clock)
        self.assertIsInstance(result, float)
        clock.tick.assert_called_once()

    def test_checkpoint_exists_before_close(self):
        with tempfile.TemporaryDirectory() as output:
            writer = ResultWriter(output, 1)
            try:
                record = {'run': 1, 'status': 'running', 'blocks': []}
                writer.checkpoint(record)
                writer.pending.result()
                with (Path(output) / 'behavior_data_1.pkl').open('rb') as stream:
                    self.assertEqual(pickle.load(stream)['status'], 'running')
                self.assertTrue((Path(output) / 'events_1.tsv').exists())
            finally:
                writer.close()


if __name__ == '__main__':
    unittest.main()
