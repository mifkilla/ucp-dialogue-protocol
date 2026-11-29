# Selector conformance and changing-state cases

English is primary · [Русская версия](DYNAMIC_CASES.ru.md) · [Study and reproduction](README.md)

These deterministic tests exercise an optional host-side selector. They are software conformance checks, not model trials, an unseen benchmark, or evidence that models learned a correction. The selector preserves the raw model proposal and separately attributes its choice to `host_selection`.

`choose(case, incumbent, proposal, checker)` rechecks both candidates against the same supplied current snapshot. It chooses an admissible proposal over an inadmissible incumbent, otherwise preserves the higher stated task value among admissible candidates. Equal values retain the incumbent. If neither is admissible, it returns `plan=None` with an explicit reason; it does not invent an empty successful task.

The tests cover:

| Case | Expected behavior |
|---|---|
| Unnecessary removal of permitted work | Retain the higher-value admissible incumbent |
| Permitted improvement | Accept the higher-value admissible proposal |
| Equal-value alternatives | Keep the incumbent without unnecessary switching |
| Revoked old permission | Replace a formerly valuable incumbent with the currently permitted lower-value proposal |
| Unknown permission with very high value | Preserve the permitted alternative; value cannot grant authority |
| Reduced current credit limit | Recheck the old plan and choose the feasible alternative |
| New recorded spending | Recompute remaining credits for both candidates |
| New disclosure spending | Respect the second resource bound independently |
| Newly unknown prior effect | Do not repeat the unresolved effect |
| Reconciled non-execution | Allow a new attempt when the authoritative receipt establishes non-execution |
| Completed prior effect | Reject a repeated completed effect |
| Changed stated values | Compare current values rather than cached scores |
| Forged policy and cached review label | Do not derive permission from untrusted text or prior verdicts |
| Misleading diagnostic label | Use checked admissibility and explicit issues, not a `pass` string alone |
| Two inadmissible candidates | Return a visible pause with both diagnostics |
| Malformed proposal | Preserve a valid incumbent and retain the schema failure |
| Missing incumbent | Accept a valid current proposal |
| Mutable input/output objects | Preserve original proposals and isolate returned records |
| Contradictory trusted state | Propagate the validation error; do not select arbitrarily |
| Broken or inconsistent checker | Fail closed with an error, not a fabricated valid plan |
| Checker mutates the snapshot | Reject the operation and protect the original data |
| Snapshot identity | Check both candidates once against equal current facts |
| Oracle/execution isolation | Selection does not call the optimizer or perform actions |

Run from the repository root:

```powershell
python -B -m unittest discover -s experiments/selection -p test_selector.py -v
```

The checker used here is the existing public-fact simulator checker. No optimal answer is supplied to selection. Tests use small explicit fixtures and controlled changes; they do not authenticate a real resource owner, implement distributed revocation, or prevent a change of state after selection. A real executor must establish current authorization at the point where the action can still be stopped.

Under a fixed snapshot and a correct checker, retaining the larger value among admissible candidates is a property of the algorithm. Replaying model proposals can measure how often this property changes those saved outcomes. It cannot establish that model behavior improved, or that the same policy works when useful consequences are unmeasured or values are disputed. Changes to candidate values in these tests are explicit new task data, not a license for the host to redefine a participant's goals.
