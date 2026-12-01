# 007 Fundamentals Dependency Failure Crash

## Real-world problem

A dependency outage can propagate into upstream services.

## Observable symptoms

HTTP 502/503 responses, increased latency or upstream service failure.

## Reproduce

From the FailureLab project root, with required services running:

```bash
./bin/lab run 007 --seed 44
```

The run prints its artifact directory.
Inspect observations.json, finding.json and result.json there.

A passed experiment means its verification logic completed.
It does not necessarily mean the application is correct.

## Previously observed baseline

Three HTTP 502 responses; average latency approximately 7.85 seconds.

## Current engineering status

Failure isolation verified; slow error response requires investigation.

## Learning sequence

1. Reproduce the behaviour.
2. Follow [diagnosis.md](diagnosis.md).
3. Establish the root cause using evidence.
4. Follow [solution.md](solution.md).
5. Compare before-and-after measurements.
