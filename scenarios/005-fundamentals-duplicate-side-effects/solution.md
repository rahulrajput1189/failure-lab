# Solution: 005 Fundamentals Duplicate Side Effects

## Recommended engineering approach

Persist an idempotency key scoped to the caller and operation.
Enforce uniqueness in PostgreSQL and associate the key with
a request fingerprint and operation state.

Handle concurrent requests atomically.
Reject reuse of the same key with a different payload.
Coordinate downstream side effects with durable operation identities.
A simple Redis lock alone does not guarantee crash-safe idempotency.

## Why this solution is needed

Repeated requests can create duplicate business side effects.

## Verification procedure

Send the same request twice and then concurrently.
Verify exactly one order, one payment and one inventory deduction.
Test process interruption and retry after an ambiguous response.
Confirm that different logical requests still create separate orders.

## Before

Two HTTP 201 responses, two orders, two payments, stock 10 -> 8.

## After

Not independently measured in this documentation step.

## Status

Duplicate side effects confirmed; fix pending.

## Completion criteria

- Root cause supported by evidence.
- Fix implemented or existing protection demonstrated.
- Relevant verification executed.
- Before-and-after evidence recorded where applicable.
- Original failure remains reproducible in a controlled environment.

A proposed solution is not a verified solution.
