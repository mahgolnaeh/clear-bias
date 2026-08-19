# D2 `None` — 8 of 80 Runs

Scope: the 80 completed Taneri baseline runs audited before this document was created.

> Evidence note: the run database and trace artifacts are not committed in this repository. The run-specific findings below come from the completed runtime-trace audit, not from version-controlled source files.

## Failure set

```text
80 total runs
├── 72 → final D2 resolved
└──  8 → final D2 = None
```

```text
19, 25, 30, 36, 52, 56, 58, 74
```

## What all 8 have in common

```text
Prompt 4
  ↓
model produced D2 judgments
for both effect branches
  ↓
branch judgments differed
  ↓
no single branch was selected
  ↓
_resolve_d2_earlier()
  ↓
AMBIGUOUS
```

Therefore:

```text
Prompt 4 failure                 = 0 / 8
model gave no D2 judgment        = 0 / 8
Prompt 4 branch ambiguity        = 8 / 8
```

## Two observed subgroups

| Runs | Prompt 9 | Final reason D2 stayed `None` |
|---|---|---|
| 19, 30, 36, 52, 74 | did not clarify a usable single D2 value | Prompt 4 remained ambiguous |
| 25, 56, 58 | contained D2 content that Prompt 9 parser did not successfully use | Prompt 4 ambiguity was not resolved by parsed Prompt 9 |

## Prompt 9 parser cases

```text
run 25 → Prompt 9 had:
         Risk of Bias for Assignment to Intervention = Some concerns

run 56 → Prompt 9 had:
         Risk-of-bias judgment for Assignment to Intervention = Some concerns

run 58 → Prompt 9 had two differing branch values:
         assignment = Low
         adhering   = Some concerns
```

Interpretation:

```text
run 25 → parser improvement can potentially resolve D2
run 56 → parser improvement can potentially resolve D2
run 58 → parser improvement alone does NOT remove ambiguity
```

## Current code path

```text
Prompt 4
  ↓
_extract_domain2()
  ↓
[(branch, value), ...]
  ↓
_resolve_d2_earlier()
  ├─ all values same → one D2 value
  └─ values differ   → AMBIGUOUS
                          │
Prompt 9 parsed D2 ───────┤
                          ▼
                    _resolve_field()
                          │
                          ▼
                     final D2
```

## Important distinction

```text
D2=None in these 8 runs
≠ model failed to judge D2

D2=None
= interpretation/resolution could not select one final D2 value
```

## Next investigation boundary

Do not treat all 8 as one parser bug.

```text
method/output ambiguity: 8 / 8
Prompt 9 parsing limitation: 3 / 8
still ambiguous after seeing both Prompt 9 branches: run 58
```
