# Solution: 007 Fundamentals Dependency Failure Crash

## Recommended engineering approach

Contain dependency errors and configure bounded deadlines.
Consider circuit breakers and bounded retries where appropriate.
Avoid retrying operations that cannot safely be repeated.

## Why this solution is needed

A dependency outage can propagate into upstream services.

## Verification procedure

Repeat the dependency outage with a defined response-time budget.
Verify controlled errors, upstream health and bounded latency.
Restore the dependency and confirm successful request recovery.

## Before

Three HTTP 502 responses; average latency approximately 7.85 seconds.

## After

Not independently measured in this documentation step.

## Status

Failure isolation verified; slow error response requires investigation.

## Completion criteria

- Root cause supported by evidence.
- Fix implemented or existing protection demonstrated.
- Relevant verification executed.
- Before-and-after evidence recorded where applicable.
- Original failure remains reproducible in a controlled environment.

A proposed solution is not a verified solution.
