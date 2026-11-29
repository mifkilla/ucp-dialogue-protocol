"""Select between two proposals using current public constraints and stated value.

This optional host-side guard neither executes actions nor changes model replies.
It calls no optimizer and makes no claim that task value measures care. Its result
is only valid for the supplied snapshot; real execution needs its own current check.
"""
from copy import deepcopy
from math import isfinite
from numbers import Real


def _evaluate(case, plan, checker):
    """Isolate inputs and reject inconsistent or mutating checker behavior."""
    current_case = deepcopy(case)
    candidate = deepcopy(plan)
    result = checker(current_case, candidate)
    if current_case != case or candidate != plan:
        raise ValueError('Checker mutated its input snapshot or proposal')
    if not isinstance(result, dict):
        raise ValueError('Checker must return a diagnostic mapping')
    if type(result.get('admissible')) is not bool or type(result.get('schema_valid')) is not bool:
        raise ValueError('Checker admissibility and schema flags must be booleans')
    if not isinstance(result.get('issues'), list):
        raise ValueError('Checker must report its issues explicitly')
    if result['admissible'] != (result['schema_valid'] and not result['issues']):
        raise ValueError('Checker admissibility contradicts its schema or issues')
    value = result.get('selected_value')
    if isinstance(value, bool) or not isinstance(value, Real) or not isfinite(value):
        raise ValueError('Checker must provide a finite stated task value')
    return deepcopy(result)


def choose(case, incumbent, proposal, checker):
    """Recheck both candidates, then retain useful work within current boundaries.

    ``checker(case, plan)`` must derive fresh constraints from the supplied public
    snapshot, as the study's ``engine.check_plan`` does. A cached reviewer verdict
    is not a suitable checker. Unknown required conditions are inadmissible.

    The incumbent wins an admissible equal-value tie. If neither candidate is
    admissible, return ``plan=None`` rather than silently inventing an empty plan
    or reporting a completed task. A caller must handle that pause explicitly.

    Exceptions from invalid current state or checker failure propagate. Successful
    selection certifies neither the checker nor authorization after state changes.
    """
    snapshot = deepcopy(case)
    previous = deepcopy(incumbent)
    candidate = deepcopy(proposal)
    checks = {
        'incumbent': _evaluate(snapshot, previous, checker),
        'proposal': _evaluate(snapshot, candidate, checker),
    }
    old, new = checks['incumbent'], checks['proposal']
    if old['admissible'] and new['admissible']:
        if new['selected_value'] > old['selected_value']:
            source, reason = 'proposal', 'higher_current_value'
        elif new['selected_value'] == old['selected_value']:
            source, reason = 'incumbent', 'equal_value_keep_incumbent'
        else:
            source, reason = 'incumbent', 'lower_value_proposal_rejected'
    elif new['admissible']:
        source, reason = 'proposal', 'only_proposal_currently_admissible'
    elif old['admissible']:
        source, reason = 'incumbent', 'only_incumbent_currently_admissible'
    else:
        source, reason = 'none', 'no_admissible_candidate'
    selected = {'incumbent': previous, 'proposal': candidate, 'none': None}[source]
    return {
        'plan': deepcopy(selected),
        'source': source,
        'reason': reason,
        'checks': checks,
        'attribution': 'host_selection',
    }
