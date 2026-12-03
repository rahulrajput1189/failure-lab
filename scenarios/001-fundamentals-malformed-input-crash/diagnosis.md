# Professional diagnosis — Scenario 001

## 1. Detect the symptom

Customer receives:

```text
HTTP/1.1 502 Bad Gateway
orders service unavailable
```

Do not conclude that Orders has crashed merely
because Gateway returned HTTP 502.

## 2. Measure the failure

For a running manual reproduction, inspect Gateway:

```bash
curl -sS http://localhost:18080/metrics |
  grep '^http_server_requests_total{'
```

Observed during the manual investigation:

```text
http_server_requests_total{method="POST",route="/orders",service="gateway",status="502"} 1
```

This establishes a measurable request failure.

The automated runner captures equivalent metrics
from its dynamically allocated ports.

## 3. Isolate the affected component

```bash
curl -i http://localhost:18081/health
```

Observed HTTP 200.

The service remains reachable. This does not prove
that its business endpoints work correctly.

Inspect Gateway logs:

```bash
tail -25 .local/scenario-001/gateway.log
```

Observed:

- Message: proxy request failed
- Target service: orders
- Error: EOF
- Method: POST
- Path: /orders

The Gateway did not receive a complete downstream
HTTP response.

## 4. Correlate the request

Manual investigation request ID:

```text
ad1ece10-b5d1-4797-b317-3ffb576981ba
```

The same ID appeared in Gateway and Orders logs.

For an automated run:

```bash
ARTIFACT=$(ls -td .local/runs/*-001-fundamentals-* | head -1)

grep 'proxy request failed' "$ARTIFACT/gateway.log"
grep 'panic serving' "$ARTIFACT/orders-broken.log"
cat "$ARTIFACT/diagnostic-evidence.json"
```

Use the requestId from diagnostic-evidence.json
to correlate both services.

## 5. Identify the root cause

Observed Orders stack trace:

```text
http: panic serving ... unexpected EOF

main.createOrder(...)
    services/orders/main.go:105
```

Inspect the corresponding application code:

```bash
nl -ba services/orders/main.go | sed -n '97,125p'
```

The injected implementation calls panic(err)
when JSON decoding fails.

The original implementation handles the error
and returns HTTP 400.

Go's HTTP server recovers the handler panic and
closes the affected connection.

Gateway receives EOF and returns HTTP 502.

## 6. Investigate distributed traces

```bash
./bin/lab traces
```

The manual investigation showed POST /orders
traces involving Gateway and Orders.

Inspect the relevant trace in Jaeger:

http://localhost:16686

Use timestamps, span attributes and request
correlation where available.

The trace listing alone does not establish the
HTTP status or exact root cause.

Automated trace capture is not implemented
by this scenario runner.

## 7. Confirm the diagnosis

Evidence required:

- Malformed input causes HTTP 502.
- Gateway records a downstream EOF.
- Orders records a panic for the correlated request.
- Stack trace identifies createOrder.
- Orders remains operational.
- Restoring controlled error handling removes
  the reproduced failure.

All these checks passed in the automated run.

## Professional lesson

Health checks describe limited aspects of service
health. Business endpoint metrics, correlated logs
and stack traces are essential for diagnosis.
