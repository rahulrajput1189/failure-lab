# 001 Fundamentals Malformed Input Crash

## Real-world problem

Malformed requests can crash a service or produce unexpected server errors.

## Observable symptoms

HTTP 500 responses, connection resets, panic logs or unhealthy services following invalid requests.

## Reproduce

From the FailureLab project root, with required services running:

```bash
./bin/lab run 001 --seed 44
```

The run prints its artifact directory.
Inspect observations.json, finding.json and result.json there.

A passed experiment means its verification logic completed.
It does not necessarily mean the application is correct.

## Previously observed baseline

Five malformed payloads returned HTTP 400; Orders remained healthy.

## Current engineering status

Protection observed for tested inputs; broader validation pending.

## Learning sequence

1. Reproduce the behaviour.
2. Follow [diagnosis.md](diagnosis.md).
3. Establish the root cause using evidence.
4. Follow [solution.md](solution.md).
5. Compare before-and-after measurements.
