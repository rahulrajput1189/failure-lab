# 004 Fundamentals Concurrency Race Condition

## Real-world problem

Concurrent requests can violate business invariants.

## Observable symptoms

Overselling, negative stock, lost updates or inconsistent results under concurrent traffic.

## Reproduce

From the FailureLab project root, with required services running:

```bash
./bin/lab run 004 --seed 44
```

The run prints its artifact directory.
Inspect observations.json, finding.json and result.json there.

A passed experiment means its verification logic completed.
It does not necessarily mean the application is correct.

## Previously observed baseline

20 requests, 5 HTTP 200, 15 HTTP 400, final stock 0.

## Current engineering status

No overselling observed under the tested workload.

## Learning sequence

1. Reproduce the behaviour.
2. Follow [diagnosis.md](diagnosis.md).
3. Establish the root cause using evidence.
4. Follow [solution.md](solution.md).
5. Compare before-and-after measurements.
