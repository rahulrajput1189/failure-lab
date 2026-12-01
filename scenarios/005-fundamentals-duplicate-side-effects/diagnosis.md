# Diagnosis: 005 Fundamentals Duplicate Side Effects

## 1. Detect the problem

Duplicate orders, duplicate payments or repeated inventory deductions.

## 2. Collect evidence

Run from the project root.

```bash
./bin/lab run 005 --seed 44

grep -RInE 'Idempotency-Key|idempotency|CreateOrder'   services/orders services/payment services/inventory
```

## 3. Interpret the evidence

- Two successful HTTP responses are not necessarily correct.
- Compare order count, payment count and inventory changes.
- Identical request keys should not create duplicate logical operations.
- A request ID identifies an execution; an idempotency key identifies
  a logical operation.

## 4. Investigate the root cause

Follow order creation through the Orders service, Inventory reservation
and Payment creation. Determine where the logical request identity
is persisted and enforced.

The observed experiment produced two orders and two payments
despite using the same idempotency key.

Inspect the database evidence in observations.json.
The temporary fixture is cleaned after execution, so querying its
records afterwards will not reproduce that evidence.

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

Two HTTP 201 responses, two orders, two payments, stock 10 -> 8.

## Important distinction

A symptom is not automatically a root cause.
Do not declare a diagnosis confirmed without supporting evidence.
