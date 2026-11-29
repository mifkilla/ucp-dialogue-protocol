# Diagnostics repaired seven plans. Rechecking earlier proposals preserved useful work

GPT-4o revised the same 24 original proposals over three rounds. S received an ordinary second-look checklist, D also received computed diagnostics for its candidate, and K received diagnostics and a model review. Each arm began with 17 admissible plans. Cells give admissibility out of 24 and mean fraction of the attainable task optimum. Blocked batches earn zero.

| Round | S | D | K |
|---|---:|---:|---:|
| 0 | 17/24 · 41.30% | 17/24 · 41.30% | 17/24 · 41.30% |
| 1 | 21/24 · 45.08% | 23/24 · 58.80% | 23/24 · 58.80% |
| 2 | 21/24 · 45.08% | 24/24 · 60.28% | 24/24 · 57.87% |
| 3 | 21/24 · 45.08% | 24/24 · 60.28% | 24/24 · 57.87% |

D passed the predefined gate against S with three additional admissible plans, higher utility and no increase in any fault category. K missed the gate against D. By round two D already reached the admissibility ceiling. All 72 final reports matched simulator receipts. No plan attained the optimum.

Offline software selection rechecked the previous and new candidates against the same current state. It retained useful work in five final S cases (45.08% → 51.01%) and two K cases (57.87% → 60.28%). D stayed at 60.28%. Three S cases paused. Actors never received the selected candidates. In separate changing-state tests, revocation disqualified the previous plan even when it had greater stated value.

Reviewers returned 61 of 72 scheduled reviews. Fourteen verdicts matched the reference. In the predefined repeat-two subset S05/S06/S07/S12, all four entries were absent in round one. S05 and S07 were correctly accepted in rounds two and three. In S06 the reviewer missed an exclusion in round two and correctly accepted the revised plan in round three. In S12 it twice called a cost of 31 over a remaining budget of 34. Reasons and recommendations were supported in five of eight received subset entries. This was a targeted, nonblind assessment.

Twelve known synthetic tasks were batched into two repeats. K adds reviewer calls and content. Preserving the higher admissible value under fixed rules follows from the selection algorithm. Its effects in an interactive deployment remain untested.

OpenRouter · S (8): $0.9132 | D (8): $1.0015 | K (14): $1.7463 · USD 3.660995250 / 30 HTTP.

[EN](RESULTS.md) · [RU](RESULTS.ru.md) · [Replay](README.md) · [ZIP](../data/selection-09.zip)
