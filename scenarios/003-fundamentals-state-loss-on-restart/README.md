# 003 Fundamentals State Loss On Restart

## Real-world problem

Business state may disappear when a service process restarts.

## Observable symptoms

Previously successful operations disappear or return different state after restart.

## Reproduce

From the FailureLab project root, with required services running:

```bash
./bin/lab run 003 --seed 44
```

The run prints its artifact directory.
Inspect observations.json, finding.json and result.json there.

A passed experiment means its verification logic completed.
It does not necessarily mean the application is correct.

## Previously observed baseline

Stock 10 -> 7 -> restart -> 7; database stock 7.

## Current engineering status

Persistence protection verified for the tested restart.

## Learning sequence

1. Reproduce the behaviour.
2. Follow [diagnosis.md](diagnosis.md).
3. Establish the root cause using evidence.
4. Follow [solution.md](solution.md).
5. Compare before-and-after measurements.
