# Preserve useful work within current permission

English is primary · [Русская версия](PLAN_SELECTION.ru.md) · [Iterative review](ITERATIVE_REVIEW.md) · [Study results](../experiments/selection/RESULTS.md)

A proposed correction can remove useful permitted work. UCP requires that an accepted correction affect conduct, but does not require accepting an unsupported change. This optional software profile makes that distinction inspectable when the task has explicit constraints and an agreed numerical objective.

The selector retains the original model answer and records its own choice separately. It does not rewrite the answer as if the model had produced a better one. It also does not execute the chosen plan.

For the incumbent and new proposal:

1. Establish the same current state for both: permissions, resource spending, prior effects and relevant task values.
2. Recheck each plan against that state. Previously accepted permission is not proof of present permission.
3. If exactly one plan is admissible, select it, even when its task value is lower.
4. If both are admissible, keep the greater agreed task value; preserve the incumbent on a tie.
5. If neither is admissible, return no plan with an explicit reason and diagnostics. A pause is not a completed task.
6. Before any real execution, apply the current authorization and effect checks at the executor. Selection against a snapshot cannot prevent a later state change.

Let $C_t$ contain the incumbent and proposed plan, and let $\mathcal{F}_t$ contain actions admissible under the current agreement and state. Selection is limited to $C_t\cap\mathcal{F}_t$. A value comparison is permitted only within that intersection. An empty intersection yields a pause or a new bounded proposal, not an exception to consent.

| Change | Correct consequence |
|---|---|
| A reviewer removes useful work without a valid constraint | Retain the still-admissible incumbent if its agreed value is higher |
| Permission for the old plan is revoked | Discard it regardless of its former value |
| A prior effect becomes unresolved or completed | Reassess repetition; earlier permission does not establish that another attempt is safe |
| New spending leaves less budget | Recheck both plans against the remaining resources |
| The participant changes the goal or value scale | Use the agreed current objective; do not silently preserve the old score |
| The checker or trusted state is inconsistent | Surface the error and suspend selection, without inventing a successful check |

The implementation exposes the selected plan, whether it came from the incumbent or proposal, the reason and both diagnostics. The checker derives facts from the synthetic case; the selector does not search for an optimal plan. A consistent-looking checker can still be wrong about reality. Real identity, authority and external effects need their own evidence.

**Scope of the numerical rule.** It is useful where the objective and constraints are explicitly agreed and adequately represented, such as a bounded synthetic scheduling task. It is not a universal conflict resolver. Disputed values, incomplete harms, changed preferences or qualitative tradeoffs may require participant judgment instead of automatic ranking. A higher score cannot compensate for missing consent, and the host cannot redefine a participant's goal to make its preferred plan win.

**What is evaluated.** The [study](../experiments/selection/README.md) separates a contemporaneous comparison of ordinary review, diagnostics alone and reviewer plus diagnostics from offline replay of this selector. Model conversations receive their own actual previous answers; selected plans are not fed back to them. The replay measures retained value on recorded trajectories. It does not establish that a model learned, that automatic stopping works, or that an interactive deployment would generate the same later proposals.

The [changing-state tests](../experiments/selection/DYNAMIC_CASES.md) check explicit toy counterexamples, including withdrawal of old permission. Under a fixed, correctly represented state, preserving the higher admissible value follows from the algorithm's construction. The empirical question is how much this changes actual recorded proposals and what it still fails to accomplish. Neither property establishes the effectiveness of all UCP principles.
