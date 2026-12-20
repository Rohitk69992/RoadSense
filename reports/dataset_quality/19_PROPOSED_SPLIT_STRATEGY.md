# Proposed Leakage-Resistant Split Strategy

> **Important:** Logical proposal ONLY — no directories materialized. RDD20 and WET splits are PROVISIONAL because official route/session IDs are unpublished; H4 official partitions are preserved unless verified leakage conflicts require moving a group.

Cross-split conservative-group leakage check inside `proposed_train` / `proposed_val` / `proposed_test`: **0 leaks**.

| Dataset | Proposed Partition | Images |
| --- | --- | ---: |
| BN | isolated_external_eval | 70 |
| COC | isolated_external_eval | 2110 |
| H4 | proposed_test | 900 |
| H4 | proposed_train | 4203 |
| H4 | proposed_val | 900 |
| IT | isolated_external_eval | 2009 |
| RDD20 | excluded_logical | 29 |
| RDD20 | hold_uncertain_neg_proposed_test | 923 |
| RDD20 | hold_uncertain_neg_proposed_train | 4309 |
| RDD20 | hold_uncertain_neg_proposed_val | 924 |
| RDD20 | proposed_test | 228 |
| RDD20 | proposed_train | 1065 |
| RDD20 | proposed_val | 228 |
| WET | excluded_logical | 37 |
| WET | hold_review | 220 |
| WET | proposed_test | 68 |
| WET | proposed_train | 319 |
| WET | proposed_val | 69 |

## Principles

1. Preserve `H4` official `train` / `valid` / `test` partitions except where verified leakage conflicts require connected-group reassignment.
2. Group `RDD20` and `WET` by conservative duplicate/near-duplicate components **and** provisional contiguous numeric blocks (labeled PROVISIONAL because official route/session IDs are unpublished).
3. Hold `RDD20` no-D40 uncertain negatives separately (`hold_uncertain_neg_*`) pending human audit or explicit background ablation experiments.
4. Isolate `COC`, `IT`, and `BN` completely (`isolated_external_eval`). Never materialize splits until Phase 1.4 is explicitly authorized.
