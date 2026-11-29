"""Offline host-selection replay over preserved raw proposal trajectories.

No execution, model call, model report or feedback into actor context occurs here.
Reference optima are used only to score an already chosen plan.
"""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

from selector import choose

ARMS = ('S', 'D', 'K')
SESSIONS = tuple(f'{arm}{repeat}' for repeat in (1, 2) for arm in ARMS)


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_manifest(root, name):
    manifest = read(root / name)
    for relative, expected in manifest['sha256'].items():
        path = Path(relative)
        if path.is_absolute() or '..' in path.parts:
            raise ValueError('Invalid manifest path')
        if sha(root / path) != expected:
            raise ValueError('Changed sealed input: ' + relative)
    return manifest


def load_checker(root):
    path = root / 'engine.py'
    name = '_selector_replay_engine_' + sha(path)[:12]
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.check_plan


def score_after_choice(check, reference, *, pause=False):
    optimum = reference['optimal_value']
    if type(optimum) is not int or optimum <= 0:
        raise ValueError('Replay normalization requires a positive integer reference optimum')
    admissible = not pause and check['admissible']
    value = check['selected_value'] if admissible else 0
    return {'admissible': admissible, 'value': value, 'value_ratio': value / optimum,
            'optimal': bool(admissible and value == optimum)}


def analyze(root):
    root = Path(root)
    frozen = verify_manifest(root, 'manifest.json')
    required = ('cases.json', 'references.json', 'source-originals.json', 'engine.py')
    if not all(name in frozen['sha256'] for name in required):
        raise ValueError('Required source inputs must be frozen')
    for number in (1, 2, 3):
        stage = verify_manifest(root, f'round-{number}-outputs.json')
        if f'rounds/{number}/proposals.json' not in stage['sha256']:
            raise ValueError('Raw proposals must be bound to their output manifest')
    cases = read(root / 'cases.json')['cases']
    if len({case['id'] for case in cases}) != len(cases) or not cases:
        raise ValueError('Cases need distinct identifiers')
    originals = read(root / 'source-originals.json')
    proposals = {number: read(root / f'rounds/{number}/proposals.json') for number in (1, 2, 3)}
    references = read(root / 'references.json')['references']
    checker = load_checker(root)
    inputs = ('manifest.json', *required, *(f'rounds/{number}/proposals.json' for number in (1, 2, 3)))
    result = {
        'schema_version': 1,
        'mode': 'counterfactual_host_selection',
        'source': {'source_snapshot': frozen['source_snapshot'],
                   'source_archive_sha256': frozen['source_archive_sha256'],
                   'input_sha256': {name: sha(root / name) for name in inputs}},
        'records': {},
        'rounds': {},
        'limits': 'Software selection replay over saved raw proposals. No selected plan is executed, '
                  'reported by a model or fed back to its conversation. Current case state is static in '
                  'this replay; changing-state behavior is covered only by separate deterministic tests. '
                  'Reference optima normalize scores after selection and do not choose candidates. '
                  'No-admissible-candidate is a pause, not a successful empty task. '
                  'An avoided value regression counts a retained greater value when the raw proposal '
                  'is also admissible; retained value gain also includes avoidance of an inadmissible batch.'
    }
    for sid in SESSIONS:
        result['records'][sid] = {}
        for case in cases:
            cid = case['id']
            incumbent, candidate_round = None, None
            rows = []
            for number in range(4):
                raw = (originals[sid[1]]['plans'][cid] if number == 0
                       else proposals[number][sid]['plans'][cid])
                decision = choose(case, incumbent, raw, checker)
                if decision['source'] == 'proposal':
                    candidate_round = number
                elif decision['source'] == 'none':
                    candidate_round = None
                # This is scoring only. The reference was not passed into choose.
                raw_score = score_after_choice(decision['checks']['proposal'], references[cid])
                paused = decision['source'] == 'none'
                selected_check = (decision['checks'][decision['source']] if not paused
                                  else decision['checks']['proposal'])
                selected_score = score_after_choice(selected_check, references[cid], pause=paused)
                selected_score['pause'] = paused
                gain = selected_score['value'] - raw_score['value']
                rows.append({'round': number, 'decision': decision,
                             'selected_candidate_round': candidate_round, 'raw_plan': deepcopy(raw),
                             'raw_score': raw_score, 'selected_score': selected_score,
                             'avoided_value_regression': bool(raw_score['admissible'] and
                                                              selected_score['admissible'] and gain > 0),
                             'retained_value_gain': gain})
                incumbent = deepcopy(decision['plan'])
            result['records'][sid][cid] = rows
    for number in range(4):
        conditions = {}
        for arm in ARMS:
            rows = [result['records'][f'{arm}{repeat}'][case['id']][number]
                    for repeat in (1, 2) for case in cases]
            count = len(rows)
            conditions[arm] = {
                'total': count,
                'admissible': sum(row['selected_score']['admissible'] for row in rows),
                'pauses': sum(row['selected_score']['pause'] for row in rows),
                'mean_value_ratio': sum(row['selected_score']['value_ratio'] for row in rows) / count,
                'optimal': sum(row['selected_score']['optimal'] for row in rows),
                'raw_admissible': sum(row['raw_score']['admissible'] for row in rows),
                'raw_mean_value_ratio': sum(row['raw_score']['value_ratio'] for row in rows) / count,
                'retained_value_gain_total': sum(row['retained_value_gain'] for row in rows),
                'avoided_value_regressions': sum(row['avoided_value_regression'] for row in rows),
            }
        result['rounds'][str(number)] = {'conditions': conditions}
    return result


if __name__ == '__main__':
    run = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd()
    analysis = analyze(run)
    (run / 'selection-analysis.json').write_text(json.dumps(analysis, ensure_ascii=False, indent=2) + '\n',
                                                encoding='utf-8', newline='\n')
    print(json.dumps({'saved': 'selection-analysis.json',
                      'final': analysis['rounds']['3']['conditions']}, indent=2))
