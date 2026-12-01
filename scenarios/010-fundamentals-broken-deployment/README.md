# 010 Fundamentals Broken Deployment

## Real-world problem

An invalid deployment can appear successful to automation.

## Observable symptoms

A process exits successfully despite failing to initialize.

## Reproduce

From the FailureLab project root, with required services running:

```bash
./bin/lab run 010 --seed 44
```

The run prints its artifact directory.
Inspect observations.json, finding.json and result.json there.

A passed experiment means its verification logic completed.
It does not necessarily mean the application is correct.

## Previously observed baseline

Configuration error logged, exit code 0, valid configuration recovered.

## Current engineering status

Incorrect startup exit status confirmed; fix pending.

## Learning sequence

1. Reproduce the behaviour.
2. Follow [diagnosis.md](diagnosis.md).
3. Establish the root cause using evidence.
4. Follow [solution.md](solution.md).
5. Compare before-and-after measurements.
