# Scenario 001 — Malformed input handler panic

## Real-world problem

A customer submits malformed JSON to an API.

Instead of receiving a controlled client error, the
customer receives HTTP 502 Bad Gateway.

The Orders health endpoint continues returning HTTP 200.

This scenario teaches how to investigate a failing
business endpoint even when the service appears healthy.

## Prerequisites

- FailureLab infrastructure running
- PostgreSQL available with the existing schema
- Go and Python 3 available
- Lab CLI built

## Reproduce the complete scenario

```bash
make build
./bin/lab run 001 --seed 44
```

The runner builds the actual Orders service with a
temporary Go overlay that replaces controlled JSON
error handling with a panic.

It starts isolated Gateway and Orders processes on
available ports. It does not modify the original
application source or reset the database.

The runner establishes a baseline, reproduces the
failure, captures evidence, restores the correct
implementation and verifies recovery.

Temporary processes are stopped after execution.

## Inspect the latest evidence

```bash
ARTIFACT=$(ls -td .local/runs/*-001-fundamentals-* | head -1)

cat "$ARTIFACT/result.json"
cat "$ARTIFACT/diagnostic-evidence.json"
cat "$ARTIFACT/finding.json"
```

## Actual verified outcome

| Signal | Broken | Corrected |
|---|---|---|
| Malformed request | HTTP 502 | HTTP 400 |
| Orders health | HTTP 200 | HTTP 200 |
| Handler panic | Present | Absent in captured logs |
| Gateway EOF | Present | No additional 502 |
| Repeated requests | Failure reproduced | 6/6 controlled rejections |

The request handler failed, not the entire process.

## Investigation and correction

- [Professional diagnosis](diagnosis.md)
- [Correction and verification](solution.md)

## Learning objective

Detect, measure, isolate, investigate, prove, fix
and verify a real failure in the actual application.
