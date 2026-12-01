# Diagnosis: 001 Fundamentals Malformed Input Crash

## 1. Detect the problem

HTTP 500 responses, connection resets, panic logs or unhealthy services following invalid requests.

## 2. Collect evidence

Run from the project root.

```bash
curl -i http://localhost:8081/health

curl -i -X POST http://localhost:8080/orders   -H 'Content-Type: application/json'   --data-binary '{'

curl -i http://localhost:8081/health

./bin/lab metrics
```

## 3. Interpret the evidence

- HTTP 400 indicates that the tested invalid input was rejected.
- HTTP 500 suggests an unexpected server-side failure.
- A connection reset requires investigation of the server and network.
- Compare health before and after the malformed request.
- A healthy service alone does not prove that every request was handled correctly.

## 4. Investigate the root cause

Inspect the Orders HTTP handler and its JSON decoding logic.
Determine whether invalid input reaches business logic.

Search for decoder errors, panic recovery and validation:

    grep -RInE 'NewDecoder|Decode\(|recover\(' services/orders

Correlate any unexpected response with application logs.
Do not assume that every HTTP 500 is caused by malformed input.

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

Five malformed payloads returned HTTP 400; Orders remained healthy.

## Important distinction

A symptom is not automatically a root cause.
Do not declare a diagnosis confirmed without supporting evidence.
