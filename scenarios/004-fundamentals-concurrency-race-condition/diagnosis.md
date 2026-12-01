# Diagnosis: 004 Fundamentals Concurrency Race Condition

## 1. Detect the problem

Overselling, negative stock, lost updates or inconsistent results under concurrent traffic.

## 2. Collect evidence

Run from the project root.

```bash
./bin/lab run 004 --seed 44

go test -race ./...

grep -RInE 'UPDATE products|stock >=|RowsAffected'   services/inventory
```

## 3. Interpret the evidence

- Compare successful reservations with available stock.
- Five available units must not produce more than five
  successful one-unit reservations.
- Negative stock is a direct invariant violation.
- Go's race detector detects certain in-process memory races.
  It does not prove database transaction correctness.

## 4. Investigate the root cause

Look for separate read-check-write operations that can interleave.
Inspect whether stock validation and deduction occur atomically.
The existing conditional SQL UPDATE protects the tested reservation
operation by checking stock within the update itself.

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

20 requests, 5 HTTP 200, 15 HTTP 400, final stock 0.

## Important distinction

A symptom is not automatically a root cause.
Do not declare a diagnosis confirmed without supporting evidence.
