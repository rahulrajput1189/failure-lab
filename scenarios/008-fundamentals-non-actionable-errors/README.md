# 008 Fundamentals Non Actionable Errors

## Real-world problem

Errors may not contain enough information for effective diagnosis.

## Observable symptoms

Failures cannot be correlated with logs, traces or the originating request.

## Reproduce

From the FailureLab project root, with required services running:

```bash
./bin/lab run 008 --seed 44
```

The run prints its artifact directory.
Inspect observations.json, finding.json and result.json there.

A passed experiment means its verification logic completed.
It does not necessarily mean the application is correct.

## Previously observed baseline

Tested invalid requests returned HTTP 400 with basic error information.

## Current engineering status

Basic error contract observed; full correlation verification pending.

## Learning sequence

1. Reproduce the behaviour.
2. Follow [diagnosis.md](diagnosis.md).
3. Establish the root cause using evidence.
4. Follow [solution.md](solution.md).
5. Compare before-and-after measurements.
