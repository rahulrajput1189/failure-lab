# Solution: 002 Fundamentals Unbounded Resource Consumption

## Recommended engineering approach

Apply http.MaxBytesReader before JSON decoding.
Choose an explicit endpoint-specific maximum body size.
Map size-limit errors to HTTP 413.
Configure suitable request deadlines.

## Why this solution is needed

A single request can consume excessive CPU, memory or processing time.

## Verification procedure

Compare valid payloads below the limit and payloads above it.
Verify HTTP 413 for oversized requests.
Measure peak memory and latency during repeated bounded tests.
Verify that ordinary requests remain unaffected.

## Before

Payloads up to approximately 1 MiB returned HTTP 400.

## After

Not independently measured in this documentation step.

## Status

Resource limit not demonstrated; resource measurements and fix pending.

## Completion criteria

- Root cause supported by evidence.
- Fix implemented or existing protection demonstrated.
- Relevant verification executed.
- Before-and-after evidence recorded where applicable.
- Original failure remains reproducible in a controlled environment.

A proposed solution is not a verified solution.


## Verified isolated experiment

Run:

```bash
go test -v ./experiments/httpboundary
go test -run '^$' -bench BenchmarkRequestBody -benchmem ./experiments/httpboundary
```

Measured results are recorded in diagnostic-evidence.json.

The isolated implementation has been verified.
Integration into the actual Orders service remains pending.

Allocation measurements do not establish peak RSS
or prove a memory leak.
