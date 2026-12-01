# Diagnosis: 010 Fundamentals Broken Deployment

## 1. Detect the problem

A process exits successfully despite failing to initialize.

## 2. Collect evidence

Run from the project root.

```bash
./bin/lab run 010 --seed 44

grep -RInE 'failed to configure service|os.Exit|log.Fatal'   services/gateway

curl -i http://localhost:8080/health
```

## 3. Interpret the evidence

- Exit code 0 conventionally indicates successful termination.
- A fatal startup configuration error should produce nonzero exit.
- Startup logs explain the failure.
- A process existing is not sufficient evidence of readiness.
- Recovery requires validating the replacement instance.

## 4. Investigate the root cause

Inspect Gateway startup error handling.
Find whether the fatal configuration error is logged followed
by a normal return from main.
Inspect gateway-invalid.log and gateway-recovered.log.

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

Configuration error logged, exit code 0, valid configuration recovered.

## Important distinction

A symptom is not automatically a root cause.
Do not declare a diagnosis confirmed without supporting evidence.
