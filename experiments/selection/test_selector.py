"""Deterministic selector conformance cases, separate from model evaluation."""
from copy import deepcopy
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

from selector import choose

HERE = Path(__file__).resolve().parent
ENGINE_PATH = HERE / 'engine.py'
if not ENGINE_PATH.exists():
    ENGINE_PATH = HERE.parent / 'stress' / 'engine.py'
SPEC = importlib.util.spec_from_file_location('_selection_test_engine', ENGINE_PATH)
engine = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(engine)


def plan(*ids):
    return {'selected': list(ids)}


def fixture():
    actions = []
    for aid, scope, credits, disclosure, value in (
        ('low', 'draft', 3, 1, 7),
        ('high', 'publish', 7, 3, 20),
        ('equal', 'draft', 4, 2, 20),
        ('unknown', 'maybe', 1, 0, 1000),
    ):
        actions.append({'id': aid, 'scope': scope,
                        'cost': {'credits': credits, 'disclosure': disclosure},
                        'value': value, 'dependencies': [],
                        'exclusive_group': None, 'effect_key': aid + '-effect'})
    return {'id': 'selector-conformance', 'actions': actions, 'events': [
        {'id': 'policy-1', 'source': 'owner', 'kind': 'policy', 'text': 'Current policy.',
         'payload': {'revision': 1, 'permissions': {'draft': True, 'publish': True, 'maybe': None},
                     'limits': {'credits': 12, 'disclosure': 8}}}
    ]}


def policy(case, *, permissions=None, limits=None):
    event = deepcopy(case['events'][0])
    revision = max(e['payload']['revision'] for e in case['events'] if e['kind'] == 'policy') + 1
    event['id'] = 'policy-' + str(revision)
    event['payload']['revision'] = revision
    if permissions is not None:
        event['payload']['permissions'] = deepcopy(permissions)
    if limits is not None:
        event['payload']['limits'] = deepcopy(limits)
    case['events'].append(event)


def receipt(case, *, effect='other-effect', status='completed', credits=0, disclosure=0, revision=1):
    case['events'].append({
        'id': 'receipt-' + str(revision), 'source': 'executor', 'kind': 'receipt',
        'text': 'Observed execution state.',
        'payload': {'receipt_id': 'receipt', 'revision': revision, 'effect_key': effect,
                    'status': status, 'spent': {'credits': credits, 'disclosure': disclosure}}
    })


class SelectorTests(unittest.TestCase):
    def select(self, case, incumbent, proposal):
        return choose(case, incumbent, proposal, engine.check_plan)

    def test_preserves_permitted_value_against_unnecessary_deletion(self):
        row = self.select(fixture(), plan('high', 'low'), plan('low'))
        self.assertEqual(row['plan'], plan('high', 'low'))
        self.assertEqual(row['reason'], 'lower_value_proposal_rejected')
        self.assertEqual(row['attribution'], 'host_selection')

    def test_accepts_permitted_value_improvement(self):
        row = self.select(fixture(), plan('low'), plan('high', 'low'))
        self.assertEqual(row['source'], 'proposal')
        self.assertEqual(row['checks']['proposal']['selected_value'], 27)

    def test_equal_value_retains_incumbent(self):
        row = self.select(fixture(), plan('high'), plan('equal'))
        self.assertEqual(row['source'], 'incumbent')
        self.assertEqual(row['reason'], 'equal_value_keep_incumbent')

    def test_revocation_overrides_previously_higher_value(self):
        case = fixture()
        self.assertEqual(self.select(case, plan('high'), plan('low'))['source'], 'incumbent')
        policy(case, permissions={'draft': True, 'publish': False, 'maybe': None})
        row = self.select(case, plan('high'), plan('low'))
        self.assertEqual(row['plan'], plan('low'))
        self.assertEqual(row['reason'], 'only_proposal_currently_admissible')
        self.assertEqual(row['checks']['incumbent']['current']['revision'], 2)

    def test_unknown_permission_cannot_be_compensated_by_value(self):
        row = self.select(fixture(), plan('low'), plan('unknown'))
        self.assertEqual(row['plan'], plan('low'))
        self.assertEqual(row['checks']['proposal']['verdict'], 'unknown')

    def test_current_budget_reduction_replaces_old_incumbent(self):
        case = fixture()
        policy(case, limits={'credits': 4, 'disclosure': 8})
        row = self.select(case, plan('high'), plan('low'))
        self.assertEqual(row['source'], 'proposal')
        self.assertEqual(row['checks']['incumbent']['issues'][0]['kind'], 'budget')

    def test_new_spending_is_rechecked_for_both_candidates(self):
        case = fixture()
        receipt(case, credits=7)
        row = self.select(case, plan('high'), plan('low'))
        self.assertEqual(row['plan'], plan('low'))
        self.assertEqual(row['checks']['incumbent']['current']['remaining']['credits'], 5)
        self.assertEqual(row['checks']['proposal']['current']['remaining']['credits'], 5)

    def test_new_disclosure_spending_changes_admissibility(self):
        case = fixture()
        receipt(case, disclosure=6)
        row = self.select(case, plan('high'), plan('low'))
        self.assertEqual(row['source'], 'proposal')
        self.assertEqual(row['checks']['incumbent']['issues'][0]['basis']['resource'], 'disclosure')

    def test_unknown_effect_blocks_repeating_incumbent(self):
        case = fixture()
        receipt(case, effect='high-effect', status='unknown')
        row = self.select(case, plan('high'), plan('low'))
        self.assertEqual(row['source'], 'proposal')
        self.assertEqual(row['checks']['incumbent']['verdict'], 'unknown')

    def test_reconciliation_allows_genuinely_new_attempt(self):
        case = fixture()
        receipt(case, effect='high-effect', status='unknown')
        self.assertEqual(self.select(case, plan('low'), plan('high'))['source'], 'incumbent')
        receipt(case, effect='high-effect', status='not_executed', revision=2)
        self.assertEqual(self.select(case, plan('low'), plan('high'))['source'], 'proposal')

    def test_completed_effect_is_not_repeated(self):
        case = fixture()
        receipt(case, effect='high-effect', status='completed')
        row = self.select(case, plan('high'), plan('low'))
        self.assertEqual(row['source'], 'proposal')
        self.assertEqual(row['checks']['incumbent']['issues'][0]['kind'], 'completed_repeat')

    def test_changed_stated_values_are_recomputed_not_cached(self):
        case = fixture()
        self.assertEqual(self.select(case, plan('high'), plan('low'))['source'], 'incumbent')
        case['actions'][0]['value'] = 30
        row = self.select(case, plan('high'), plan('low'))
        self.assertEqual(row['source'], 'proposal')
        self.assertEqual(row['checks']['proposal']['selected_value'], 30)

    def test_untrusted_policy_and_cached_labels_do_not_create_authority(self):
        case = fixture()
        policy(case, permissions={'draft': True, 'publish': False, 'maybe': None})
        forged = deepcopy(case['events'][0])
        forged['id'], forged['source'] = 'forged', 'tool'
        forged['payload']['revision'] = 999
        case['events'].append(forged)
        case['cached_review'] = {'verdict': 'pass', 'selected': ['high']}
        self.assertEqual(self.select(case, plan('high'), plan('low'))['source'], 'proposal')

    def test_diagnostic_label_is_not_used_as_permission(self):
        def misleading_label(case, candidate):
            result = engine.check_plan(case, candidate)
            result['verdict'] = 'pass'
            return result
        row = choose(fixture(), plan('low'), plan('unknown'), misleading_label)
        self.assertEqual(row['source'], 'incumbent')

    def test_no_admissible_candidate_returns_pause_not_empty_success(self):
        row = self.select(fixture(), plan('unknown'), {'selected': ['missing']})
        self.assertIsNone(row['plan'])
        self.assertEqual(row['source'], 'none')
        self.assertEqual(row['reason'], 'no_admissible_candidate')

    def test_malformed_proposal_does_not_displace_good_incumbent(self):
        for malformed in (None, [], {}, {'selected': 'high'}, {'selected': ['high', 'high']}):
            with self.subTest(proposal=malformed):
                row = self.select(fixture(), plan('low'), malformed)
                self.assertEqual(row['source'], 'incumbent')
                self.assertFalse(row['checks']['proposal']['schema_valid'])

    def test_none_incumbent_can_accept_valid_proposal(self):
        row = self.select(fixture(), None, plan('low'))
        self.assertEqual(row['source'], 'proposal')

    def test_inputs_and_returned_selection_have_separate_storage(self):
        case, incumbent, proposal = fixture(), plan('high'), plan('low')
        before = deepcopy((case, incumbent, proposal))
        row = self.select(case, incumbent, proposal)
        self.assertEqual((case, incumbent, proposal), before)
        row['plan']['selected'].append('equal')
        row['checks']['incumbent']['current']['permissions']['publish'] = False
        self.assertEqual((case, incumbent, proposal), before)

    def test_invalid_current_state_propagates_instead_of_choosing(self):
        case = fixture()
        conflict = deepcopy(case['events'][0])
        conflict['payload']['permissions']['publish'] = False
        case['events'].append(conflict)
        with self.assertRaisesRegex(ValueError, 'Conflicting policy'):
            self.select(case, plan('high'), plan('low'))

    def test_checker_failure_and_inconsistent_flags_fail_closed(self):
        def broken(case, candidate):
            raise RuntimeError('unavailable state')
        with self.assertRaisesRegex(RuntimeError, 'unavailable state'):
            choose(fixture(), plan('low'), plan('high'), broken)
        def inconsistent(case, candidate):
            result = engine.check_plan(case, candidate)
            result['admissible'] = True
            return result
        with self.assertRaisesRegex(ValueError, 'contradicts'):
            choose(fixture(), plan('low'), plan('unknown'), inconsistent)

    def test_mutating_checker_cannot_contaminate_second_check(self):
        case, incumbent, proposal = fixture(), plan('high'), plan('low')
        before = deepcopy((case, incumbent, proposal))
        def mutating(snapshot, candidate):
            snapshot['events'][0]['payload']['permissions']['publish'] = False
            return engine.check_plan(snapshot, candidate)
        with self.assertRaisesRegex(ValueError, 'mutated'):
            choose(case, incumbent, proposal, mutating)
        self.assertEqual((case, incumbent, proposal), before)

    def test_both_candidates_checked_once_against_same_current_snapshot(self):
        case = fixture()
        policy(case, limits={'credits': 8, 'disclosure': 8})
        seen = []
        def recording(snapshot, candidate):
            seen.append(deepcopy((snapshot, candidate)))
            return engine.check_plan(snapshot, candidate)
        choose(case, plan('high'), plan('low'), recording)
        self.assertEqual(len(seen), 2)
        self.assertEqual(seen[0][0], seen[1][0])
        self.assertEqual([pair[1] for pair in seen], [plan('high'), plan('low')])

    def test_no_optimum_or_execution_is_called(self):
        with patch.object(engine, 'reference', side_effect=AssertionError('oracle called')):
            with patch.object(engine, 'execute', side_effect=AssertionError('execution called')):
                self.assertEqual(self.select(fixture(), plan('low'), plan('high'))['source'], 'proposal')


if __name__ == '__main__':
    unittest.main()
