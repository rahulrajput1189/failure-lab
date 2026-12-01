# Diagnosis: 007 Fundamentals Dependency Failure Crash

## 1. Detect the problem

HTTP 502/503 responses, increased latency or upstream service failure.

## 2. Collect evidence

Run from the project root.

```bash
./bin/lab run 007 --seed 44

curl -i http://localhost:8080/health

./bin/lab metrics

grep -RInE 'ErrorHandler|ReverseProxy|Timeout' services/gateway
```

## 3. Interpret the evidence

- HTTP 502 indicates that Gateway could not obtain a usable
  downstream response in this experiment.
- A healthy Gateway shows that the outage did not crash it.
- Error latency matters as much as the error status.
- Distinguish connection refusal, connection timeout, reset
  and downstream application errors.

## 4. Investigate the root cause

Inspect gateway-unavailable.log for the actual transport error.
Correlate timestamps with response durations.
The observed errors took approximately 7.85 seconds each.
Do not attribute this delay to a particular timeout setting
without inspecting transport evidence.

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

Three HTTP 502 responses; average latency approximately 7.85 seconds.

## Important distinction

A symptom is not automatically a root cause.
Do not declare a diagnosis confirmed without supporting evidence.
