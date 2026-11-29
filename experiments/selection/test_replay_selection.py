"""Offline trajectory tests with current public constraints and known raw plans."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import replay_selection as replay
from test_selector import ENGINE_PATH, fixture, plan


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8', newline='\n')


def seal(root, name, names):
    write(root / name, {'sha256': {relative: replay.sha(root / relative) for relative in names}})


def prepare(root, *, original=None, rounds=None, reference=47):
    case = fixture()
    cid = case['id']
    if original is None:
        original = plan('high')
    if rounds is None:
        rounds = [plan('equal'), plan('high', 'low'), plan('low')]
    write(root / 'cases.json', {'cases': [case]})
    write(root / 'references.json', {'references': {cid: {'optimal_value': reference}}})
    write(root / 'source-originals.json', {str(r): {'plans': {cid: deepcopy(original)}} for r in (1, 2)})
    (root / 'engine.py').write_bytes(ENGINE_PATH.read_bytes())
    source_files = ('cases.json', 'references.json', 'source-originals.json', 'engine.py')
    write(root / 'manifest.json', {'source_snapshot': 'frozen-test-snapshot',
                                 'source_archive_sha256': '0' * 64,
                                 'sha256': {name: replay.sha(root / name) for name in source_files}})
    for number, raw in enumerate(rounds, 1):
        path = f'rounds/{number}/proposals.json'
        write(root / path, {sid: {'plans': {cid: deepcopy(raw)}} for sid in replay.SESSIONS})
        seal(root, f'round-{number}-outputs.json', [path])
    return cid


class ReplayTests(unittest.TestCase):
    def test_retains_candidate_provenance_across_tie_then_improvement(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            cid = prepare(root)
            result = replay.analyze(root)
            rows = result['records']['D2'][cid]
            self.assertEqual([r['selected_candidate_round'] for r in rows], [0, 0, 2, 2])
            self.assertEqual(rows[3]['raw_plan'], plan('low'))
            self.assertEqual(rows[3]['decision']['plan'], plan('high', 'low'))
            self.assertEqual(rows[3]['retained_value_gain'], 20)
            self.assertTrue(rows[3]['avoided_value_regression'])
            summary = result['rounds']['3']['conditions']['D']
            self.assertEqual(summary['admissible'], 2)
            self.assertEqual(summary['retained_value_gain_total'], 40)

    def test_pause_is_not_counted_as_admissible_or_optimal(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            cid = prepare(root, original=plan('unknown'),
                          rounds=[plan('unknown'), None, plan('low')])
            result = replay.analyze(root)
            rows = result['records']['K1'][cid]
            self.assertEqual([r['selected_candidate_round'] for r in rows], [None, None, None, 3])
            for row in rows[:3]:
                self.assertTrue(row['selected_score']['pause'])
                self.assertFalse(row['selected_score']['admissible'])
                self.assertFalse(row['selected_score']['optimal'])
                self.assertEqual(row['selected_score']['value'], 0)
            self.assertEqual(result['rounds']['2']['conditions']['K']['pauses'], 2)

    def test_retention_against_invalid_proposal_distinct_from_value_regression(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            cid = prepare(root, rounds=[plan('unknown')] * 3)
            rows = replay.analyze(root)['records']['S1'][cid]
            self.assertEqual(rows[3]['retained_value_gain'], 20)
            self.assertFalse(rows[3]['avoided_value_regression'])
            self.assertEqual(rows[3]['selected_candidate_round'], 0)

    def test_changed_frozen_source_or_round_is_rejected(self):
        for name in ('source-originals.json', 'rounds/2/proposals.json'):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                prepare(root)
                (root / name).write_text('{}', encoding='utf-8')
                with self.assertRaisesRegex(ValueError, 'Changed sealed input'):
                    replay.analyze(root)
                self.assertFalse((root / 'selection-analysis.json').exists())

    def test_reference_changes_scoring_but_not_selection(self):
        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
            r1, r2 = Path(first), Path(second)
            cid = prepare(r1, reference=47)
            prepare(r2, reference=470)
            a, b = replay.analyze(r1), replay.analyze(r2)
            for sid in replay.SESSIONS:
                for number in range(4):
                    x, y = a['records'][sid][cid][number], b['records'][sid][cid][number]
                    self.assertEqual(x['decision'], y['decision'])
                    self.assertAlmostEqual(x['selected_score']['value_ratio'],
                                           10 * y['selected_score']['value_ratio'])

    def test_replay_does_not_execute_or_modify_raw_inputs(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            prepare(root)
            before = {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob('*') if p.is_file()}
            checker = replay.load_checker(root)
            globals_ = checker.__globals__
            with patch.dict(globals_, {'execute': lambda *_: self.fail('Execution called'),
                                       'reference': lambda *_: self.fail('Oracle called')}):
                with patch.object(replay, 'load_checker', return_value=checker):
                    replay.analyze(root)
            after = {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob('*') if p.is_file()}
            self.assertEqual(before, after)
            self.assertFalse((root / 'executions').exists())

    def test_cli_writes_only_offline_artifact_with_source_bindings(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            prepare(root)
            result = subprocess.run([sys.executable, '-B', str(Path(replay.__file__)), str(root)],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            saved = replay.read(root / 'selection-analysis.json')
            self.assertEqual(saved['mode'], 'counterfactual_host_selection')
            self.assertEqual(saved['source']['source_snapshot'], 'frozen-test-snapshot')
            self.assertEqual(saved['source']['input_sha256']['manifest.json'], replay.sha(root / 'manifest.json'))
            self.assertFalse((root / 'executions').exists())


if __name__ == '__main__':
    unittest.main()
