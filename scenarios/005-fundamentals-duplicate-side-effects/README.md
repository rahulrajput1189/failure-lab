# 005 Fundamentals Duplicate Side Effects

## Real-world problem

Repeated requests can create duplicate business side effects.

## Observable symptoms

Duplicate orders, duplicate payments or repeated inventory deductions.

## Reproduce

From the FailureLab project root, with required services running:

```bash
./bin/lab run 005 --seed 44
```

The run prints its artifact directory.
Inspect observations.json, finding.json and result.json there.

A passed experiment means its verification logic completed.
It does not necessarily mean the application is correct.

## Previously observed baseline

Two HTTP 201 responses, two orders, two payments, stock 10 -> 8.

## Current engineering status

Duplicate side effects confirmed; fix pending.

## Learning sequence

1. Reproduce the behaviour.
2. Follow [diagnosis.md](diagnosis.md).
3. Establish the root cause using evidence.
4. Follow [solution.md](solution.md).
5. Compare before-and-after measurements.
