# Diagnosis: 002 Fundamentals Unbounded Resource Consumption

## 1. Detect the problem

Increasing memory, garbage collection, latency or CPU usage while processing large request bodies.

## 2. Collect evidence

Run from the project root.

```bash
lsof -nP -iTCP:8081 -sTCP:LISTEN

ps -axo pid,pcpu,rss,command | grep -E 'orders|PID'

curl -s http://localhost:8081/metrics |   grep -E 'process_resident_memory|process_cpu|go_memstats'

./bin/lab run 002 --seed 44

ps -axo pid,pcpu,rss,command | grep -E 'orders|PID'
```

## 3. Interpret the evidence

- RSS represents resident process memory, reported by ps in KiB.
- Compare measurements before, during and after requests.
- HTTP 400 does not prove that a request-size limit exists.
- HTTP 413 indicates that a request was rejected as too large.
- Missing metrics must be treated as unavailable, not zero.
- Memory snapshots alone cannot establish peak memory consumption.

## 4. Investigate the root cause

Inspect request-body handling:

    grep -RInE 'MaxBytesReader|LimitReader|ReadAll|NewDecoder' services

Determine whether a body-size limit is applied before decoding.
Measure resource consumption under bounded, increasing payload sizes.
Distinguish allocation pressure from a persistent memory leak.

## 5. Confirm the diagnosis

Record:

- Expected behaviour.
- Actual behaviour.
- Affected component.
- Relevant measurements.
- Supporting logs, traces or database evidence.
- Alternative explanations considered.
- Confirmed root cause, or remaining uncertainty.

## Previously observed evidence

Payloads up to approximately 1 MiB returned HTTP 400.

## Important distinction

A symptom is not automatically a root cause.
Do not declare a diagnosis confirmed without supporting evidence.
