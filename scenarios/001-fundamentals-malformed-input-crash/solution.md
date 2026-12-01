# Solution: 001 Fundamentals Malformed Input Crash

## Recommended engineering approach

Validate request bodies before executing business logic.
Reject malformed JSON, invalid field types, missing required fields
and unexpected trailing JSON. Return an appropriate client error.

Use panic recovery as a final containment mechanism, not as
a substitute for input validation.

## Why this solution is needed

Malformed requests can crash a service or produce unexpected server errors.

## Verification procedure

Send malformed, empty, truncated and incorrectly typed payloads.
Verify HTTP 400, service survival and absence of unintended writes.
Also verify that valid requests continue to work.

## Before

Five malformed payloads returned HTTP 400; Orders remained healthy.

## After

Not independently measured in this documentation step.

## Status

Protection observed for tested inputs; broader validation pending.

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
