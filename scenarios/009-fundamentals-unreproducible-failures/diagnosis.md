# Diagnosis: 009 Fundamentals Unreproducible Failures

## 1. Detect the problem

The same reported operation produces different outcomes across runs.

## 2. Collect evidence

Run from the project root.

```bash
./bin/lab run 009 --seed 44

git rev-parse HEAD

docker compose ps

go version

python3 --version
```

## 3. Interpret the evidence

- Compare input sequence, configuration and initial state.
- Normalize timestamps, generated IDs and other irrelevant values.
- A matching seed controls generated inputs, not every aspect
  of thread scheduling or network timing.
- Distinguish reproducible workloads from reproducible failures.

## 4. Investigate the root cause

Inspect the seeded workload generator and observations.json.
Compare both recorded executions.

Potential causes of non-reproducibility include changing initial
state, uncontrolled randomness, concurrency, timing and
configuration drift.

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

Both seed-44 workloads produced identical quantities, statuses and final stock.

## Important distinction

A symptom is not automatically a root cause.
Do not declare a diagnosis confirmed without supporting evidence.
