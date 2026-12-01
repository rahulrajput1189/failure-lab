# Diagnosis: 003 Fundamentals State Loss On Restart

## 1. Detect the problem

Previously successful operations disappear or return different state after restart.

## 2. Collect evidence

Run from the project root.

```bash
./bin/lab run 003 --seed 44

docker compose exec -T postgres   psql -U lab -d failurelab -c   'SELECT id, name, stock FROM products ORDER BY id LIMIT 10;'
```

## 3. Interpret the evidence

- A changed process ID confirms that a different process was started.
- Compare the same business state before and after restart.
- Database state is independent evidence of persistence.
- A healthy replacement process does not prove state preservation.

## 4. Investigate the root cause

Inspect the Inventory repository and determine where stock is stored.

    grep -RInE 'UPDATE products|SELECT.*products' services/inventory

If state disappears, distinguish in-memory storage from an
uncommitted transaction or incorrect database configuration.
The existing experiment restarts an isolated Inventory process.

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

Stock 10 -> 7 -> restart -> 7; database stock 7.

## Important distinction

A symptom is not automatically a root cause.
Do not declare a diagnosis confirmed without supporting evidence.
