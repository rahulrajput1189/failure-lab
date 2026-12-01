# Diagnosis: 008 Fundamentals Non Actionable Errors

## 1. Detect the problem

Failures cannot be correlated with logs, traces or the originating request.

## 2. Collect evidence

Run from the project root.

```bash
curl -i http://localhost:8080/orders/not-a-number

curl -i http://localhost:8081/orders/not-a-number

./bin/lab run 008 --seed 44

grep -RInE 'request_id|X-Request-ID|http.Error'   services/gateway services/orders
```

## 3. Interpret the evidence

- Inspect status code, error message and X-Request-ID.
- Determine whether the error is understandable to the caller.
- Verify whether the same request ID appears in relevant logs.
- A request ID in a response alone does not prove end-to-end
  correlation.
- Error responses must not expose secrets or internal stack traces.

## 4. Investigate the root cause

Inspect request-ID middleware and error handlers.
Check whether response headers are set before WriteHeader or Write.
Inspect whether request IDs propagate across service boundaries.
Use Jaeger at http://localhost:16686 for available request traces.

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

Tested invalid requests returned HTTP 400 with basic error information.

## Important distinction

A symptom is not automatically a root cause.
Do not declare a diagnosis confirmed without supporting evidence.
