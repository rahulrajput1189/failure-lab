# Correction and verification — Scenario 001

## Root cause

An expected JSON decoding error was converted
into an uncontrolled request-handler panic.

## Broken implementation

```go
if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
    panic(err)
}
```

## Correct implementation

```go
if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
    http.Error(w, "invalid JSON", http.StatusBadRequest)
    return
}
```

Malformed client input is an expected error.
Return a controlled response and stop processing.

## Apply the correction

The automated scenario restores the binary built
from the original, correctly implemented Orders
source.

Gateway remains running, preserving its counters.

## Repeat the failing request

For a running manual reproduction:

```bash
curl -i --max-time 10 \
  -X POST http://localhost:18080/orders \
  -H 'Content-Type: application/json' \
  --data-binary '{"user_id":'
```

Expected HTTP 400 with body invalid JSON.

## Actual manual verification

| Metric | Before correction | After correction |
|---|---:|---:|
| Gateway HTTP 502 counter | 1 | 1 |
| Gateway HTTP 400 counter | 0 | 6 |
| Additional HTTP 502 | - | 0 |
| Orders health | 200 | 200 |

Six malformed requests were correctly rejected.

No panic appeared in the captured corrected logs.

## Regression verification

```bash
go test -count=1 -v ./services/orders \
  -run '^TestCreateOrder(InvalidJSON|Success)$'
```

Both tests passed during the manual investigation.

The automated runner also executes these tests.

## Automated evidence

```bash
./bin/lab run 001 --seed 44

ARTIFACT=$(ls -td .local/runs/*-001-fundamentals-* | head -1)

cat "$ARTIFACT/diagnostic-evidence.json"
cat "$ARTIFACT/finding.json"
```

Inspect:

- metrics-baseline.txt
- metrics-broken.txt
- metrics-fixed.txt
- gateway.log
- orders-broken.log
- orders-fixed.log

## Completion criteria

- Actual failure reproduced.
- Root cause demonstrated with correlated evidence.
- Correct implementation restored.
- Six repeated malformed requests return HTTP 400.
- Gateway 502 counter does not increase.
- Orders health remains HTTP 200.
- No handler panic in corrected logs.
- Malformed-input regression test passes.
- Normal order creation test passes.

## Scope

This scenario proves malformed JSON error handling.

It does not prove request-size limits, protection
against all possible invalid inputs or universal
panic recovery. Those are separate concerns.
