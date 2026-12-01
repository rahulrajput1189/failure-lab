# Solution: 003 Fundamentals State Loss On Restart

## Recommended engineering approach

Persist durable business state in PostgreSQL.
Commit changes before reporting successful completion.
Avoid relying on process-local memory as authoritative business state.

## Why this solution is needed

Business state may disappear when a service process restarts.

## Verification procedure

Start with stock 10, reserve 3, confirm stock 7,
restart the service and confirm stock remains 7.
Compare the API result with the database result.

## Before

Stock 10 -> 7 -> restart -> 7; database stock 7.

## After

Not independently measured in this documentation step.

## Status

Persistence protection verified for the tested restart.

## Completion criteria

- Root cause supported by evidence.
- Fix implemented or existing protection demonstrated.
- Relevant verification executed.
- Before-and-after evidence recorded where applicable.
- Original failure remains reproducible in a controlled environment.

A proposed solution is not a verified solution.
