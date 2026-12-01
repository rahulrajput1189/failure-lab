# Diagnosis: 006 Fundamentals Unbounded Request Duration

## 1. Detect the problem

High tail latency, client timeouts and accumulating in-flight requests.

## 2. Collect evidence

Run from the project root.

```bash
./bin/lab run 006 --seed 44

./bin/lab metrics

grep -RInE 'WithTimeout|ResponseHeaderTimeout|http.Client|ReverseProxy'   services/gateway services/orders
```

## 3. Interpret the evidence

- Compare the caller deadline with dependency response time.
- Status 0 in experiment evidence represents a transport failure,
  not an HTTP status code.
- A client timeout does not prove that the server stopped working.
- A healthy service can still contain requests waiting on dependencies.

## 4. Investigate the root cause

Inspect Gateway proxy transport configuration.
Determine whether the outgoing request has a server-controlled deadline.

The experiment uses a dependency delayed by 5 seconds and a caller
that waits only 2 seconds. The caller timed out first.

Inspect gateway-slow.log and available traces.
Additional evidence is needed to prove downstream cancellation
and resource release.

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

Caller timed out after 2002.36 ms; Gateway remained healthy.

## Important distinction

A symptom is not automatically a root cause.
Do not declare a diagnosis confirmed without supporting evidence.
