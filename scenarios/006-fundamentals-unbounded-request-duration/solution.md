# Solution: 006 Fundamentals Unbounded Request Duration

## Recommended engineering approach

Define a request deadline budget.
Propagate context cancellation to downstream requests.
Configure suitable connection and response-header timeouts.
Return a controlled timeout response before the caller deadline.

## Why this solution is needed

Requests may wait too long for a slow dependency.

## Verification procedure

Repeat the same delayed-dependency experiment.
Require a controlled server timeout response within the budget.
Verify cancellation, service health and resource recovery.
Also test normal dependency responses.

## Before

Caller timed out after 2002.36 ms; Gateway remained healthy.

## After

Not independently measured in this documentation step.

## Status

Deadline gap observed; server-side fix pending.

## Completion criteria

- Root cause supported by evidence.
- Fix implemented or existing protection demonstrated.
- Relevant verification executed.
- Before-and-after evidence recorded where applicable.
- Original failure remains reproducible in a controlled environment.

A proposed solution is not a verified solution.
