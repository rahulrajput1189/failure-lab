# 009 Fundamentals Unreproducible Failures

## Real-world problem

A failure may be difficult to reproduce reliably.

## Observable symptoms

The same reported operation produces different outcomes across runs.

## Reproduce

From the FailureLab project root, with required services running:

```bash
./bin/lab run 009 --seed 44
```

The run prints its artifact directory.
Inspect observations.json, finding.json and result.json there.

A passed experiment means its verification logic completed.
It does not necessarily mean the application is correct.

## Previously observed baseline

Both seed-44 workloads produced identical quantities, statuses and final stock.

## Current engineering status

Normalized workload reproducibility verified.

## Learning sequence

1. Reproduce the behaviour.
2. Follow [diagnosis.md](diagnosis.md).
3. Establish the root cause using evidence.
4. Follow [solution.md](solution.md).
5. Compare before-and-after measurements.
