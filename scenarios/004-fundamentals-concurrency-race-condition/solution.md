# Solution: 004 Fundamentals Concurrency Race Condition

## Recommended engineering approach

Use an atomic conditional UPDATE for simple stock deductions.
Check the number of affected rows.
For multi-record invariants, evaluate transactions, appropriate
isolation levels and row locking.

## Why this solution is needed

Concurrent requests can violate business invariants.

## Verification procedure

Start with stock 5 and submit 20 simultaneous one-unit reservations.
Require exactly 5 successes, 15 insufficient-stock responses
and final stock 0. Investigate unexpected server errors separately.

## Before

20 requests, 5 HTTP 200, 15 HTTP 400, final stock 0.

## After

Not independently measured in this documentation step.

## Status

No overselling observed under the tested workload.

## Completion criteria

- Root cause supported by evidence.
- Fix implemented or existing protection demonstrated.
- Relevant verification executed.
- Before-and-after evidence recorded where applicable.
- Original failure remains reproducible in a controlled environment.

A proposed solution is not a verified solution.
