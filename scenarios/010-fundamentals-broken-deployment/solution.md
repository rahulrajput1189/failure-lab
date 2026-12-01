# Solution: 010 Fundamentals Broken Deployment

## Recommended engineering approach

Return a nonzero exit status for fatal startup failures.
Validate configuration before accepting requests.
Use readiness checks to prevent traffic reaching unready instances.
Preserve a known-good deployment for recovery.

## Why this solution is needed

An invalid deployment can appear successful to automation.

## Verification procedure

Start an isolated instance with invalid configuration.
Require nonzero exit status and an actionable startup error.
Start another instance with valid configuration and verify readiness.

## Before

Configuration error logged, exit code 0, valid configuration recovered.

## After

Not independently measured in this documentation step.

## Status

Incorrect startup exit status confirmed; fix pending.

## Completion criteria

- Root cause supported by evidence.
- Fix implemented or existing protection demonstrated.
- Relevant verification executed.
- Before-and-after evidence recorded where applicable.
- Original failure remains reproducible in a controlled environment.

A proposed solution is not a verified solution.
