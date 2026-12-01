# 002 Fundamentals Unbounded Resource Consumption

## Real-world problem

A single request can consume excessive CPU, memory or processing time.

## Observable symptoms

Increasing memory, garbage collection, latency or CPU usage while processing large request bodies.

## Reproduce

From the FailureLab project root, with required services running:

```bash
./bin/lab run 002 --seed 44
```

The run prints its artifact directory.
Inspect observations.json, finding.json and result.json there.

A passed experiment means its verification logic completed.
It does not necessarily mean the application is correct.

## Previously observed baseline

Payloads up to approximately 1 MiB returned HTTP 400.

## Current engineering status

Resource limit not demonstrated; resource measurements and fix pending.

## Learning sequence

1. Reproduce the behaviour.
2. Follow [diagnosis.md](diagnosis.md).
3. Establish the root cause using evidence.
4. Follow [solution.md](solution.md).
5. Compare before-and-after measurements.
