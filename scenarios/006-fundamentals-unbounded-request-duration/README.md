# 006 Fundamentals Unbounded Request Duration

## Real-world problem

Requests may wait too long for a slow dependency.

## Observable symptoms

High tail latency, client timeouts and accumulating in-flight requests.

## Reproduce

From the FailureLab project root, with required services running:

```bash
./bin/lab run 006 --seed 44
```

The run prints its artifact directory.
Inspect observations.json, finding.json and result.json there.

A passed experiment means its verification logic completed.
It does not necessarily mean the application is correct.

## Previously observed baseline

Caller timed out after 2002.36 ms; Gateway remained healthy.

## Current engineering status

Deadline gap observed; server-side fix pending.

## Learning sequence

1. Reproduce the behaviour.
2. Follow [diagnosis.md](diagnosis.md).
3. Establish the root cause using evidence.
4. Follow [solution.md](solution.md).
5. Compare before-and-after measurements.
