package main

import (
	"context"
	"encoding/json"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"strings"
	"time"
)

type baselineSnapshot struct {
	SchemaVersion int              `json:"schemaVersion"`
	Name          string           `json:"name"`
	CapturedAt    time.Time        `json:"capturedAt"`
	Environment   string           `json:"environment"`
	Metrics       []ServiceMetrics `json:"metrics"`
	Traces        []TraceSummary   `json:"traces"`
	DatabaseDump  string           `json:"databaseDump"`
}

var baselineNamePattern = regexp.MustCompile(`^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$`)

func validateBaselineName(name string) error {
	if !baselineNamePattern.MatchString(name) {
		return fmt.Errorf(
			"invalid baseline name %q: use 1-64 letters, numbers, hyphens or underscores",
			name,
		)
	}
	return nil
}

func baselineDirectory(name string) string {
	return filepath.Join(projectRoot(), ".local", "baselines", name)
}

func runBaseline(args []string) error {
	if len(args) != 2 {
		return fmt.Errorf(
			"usage: lab baseline <record|show> <name>",
		)
	}

	switch args[0] {
	case "record":
		return recordBaseline(args[1])
	case "show":
		return showBaseline(args[1])
	default:
		return fmt.Errorf(
			"unknown baseline action %q: use record or show",
			args[0],
		)
	}
}

func recordBaseline(name string) error {
	if err := validateBaselineName(name); err != nil {
		return err
	}

	dir := baselineDirectory(name)

	if _, err := os.Stat(dir); err == nil {
		return fmt.Errorf("baseline %q already exists; refusing to overwrite", name)
	} else if !os.IsNotExist(err) {
		return fmt.Errorf("checking baseline directory: %w", err)
	}

	prometheusURL := os.Getenv("PROMETHEUS_URL")
	if prometheusURL == "" {
		prometheusURL = defaultPrometheusURL
	}

	jaegerURL := os.Getenv("JAEGER_QUERY_URL")
	if jaegerURL == "" {
		jaegerURL = defaultJaegerURL
	}

	ctx, cancel := context.WithTimeout(context.Background(), 60*time.Second)
	defer cancel()

	fmt.Println("→ capturing Prometheus metrics")

	prometheus, err := newPrometheusClient(prometheusURL)
	if err != nil {
		return err
	}

	metrics, err := prometheus.summary(ctx)
	if err != nil {
		return fmt.Errorf("capturing metrics: %w", err)
	}

	fmt.Println("✓ metrics captured")
	fmt.Println("→ capturing distributed traces")

	jaeger, err := newJaegerClient(jaegerURL)
	if err != nil {
		return err
	}

	traces, err := jaeger.summary(ctx, defaultLookback, defaultTraceLimit)
	if err != nil {
		return fmt.Errorf("capturing traces: %w", err)
	}

	fmt.Printf("✓ captured %d traces\n", len(traces))

	fmt.Println("→ capturing PostgreSQL data")

	if err := os.MkdirAll(filepath.Dir(dir), 0755); err != nil {
		return err
	}

	if err := os.Mkdir(dir, 0755); err != nil {
		return fmt.Errorf("creating baseline directory: %w", err)
	}

	// This directory is new and belongs exclusively to this recording.
	// Remove it if any subsequent capture operation fails.
	completed := false
	defer func() {
		if !completed {
			_ = os.RemoveAll(dir)
		}
	}()

	dumpPath := filepath.Join(dir, "database.sql")
	dumpFile, err := os.OpenFile(
		dumpPath,
		os.O_CREATE|os.O_EXCL|os.O_WRONLY,
		0600,
	)
	if err != nil {
		return err
	}

	command := exec.CommandContext(
		ctx,
		"docker",
		"compose",
		"-f",
		composeFile(),
		"exec",
		"-T",
		"postgres",
		"pg_dump",
		"-U",
		"lab",
		"-d",
		"failurelab",
		"--data-only",
		"--inserts",
	)

	var stderr strings.Builder
	command.Stdout = dumpFile
	command.Stderr = &stderr

	runErr := command.Run()
	closeErr := dumpFile.Close()

	if runErr != nil {
		return fmt.Errorf(
			"PostgreSQL dump failed: %w: %s",
			runErr,
			strings.TrimSpace(stderr.String()),
		)
	}
	if closeErr != nil {
		return fmt.Errorf("closing database dump: %w", closeErr)
	}

	fmt.Println("✓ database captured")

	snapshot := baselineSnapshot{
		SchemaVersion: 1,
		Name:          name,
		CapturedAt:    time.Now().UTC(),
		Environment:   "FailureLab",
		Metrics:       metrics,
		Traces:        traces,
		DatabaseDump:  "database.sql",
	}

	data, err := json.MarshalIndent(snapshot, "", "  ")
	if err != nil {
		return fmt.Errorf("encoding baseline: %w", err)
	}

	jsonPath := filepath.Join(dir, "baseline.json")
	tempPath := jsonPath + ".tmp"

	if err := os.WriteFile(tempPath, append(data, '\n'), 0600); err != nil {
		return fmt.Errorf("writing baseline: %w", err)
	}

	if err := os.Rename(tempPath, jsonPath); err != nil {
		_ = os.Remove(tempPath)
		return fmt.Errorf("finalizing baseline: %w", err)
	}

	completed = true

	fmt.Println()
	fmt.Println("✓ baseline recorded successfully")
	fmt.Printf("Name:      %s\n", name)
	fmt.Printf("Directory: %s\n", dir)
	fmt.Printf("Metrics:   %d services\n", len(metrics))
	fmt.Printf("Traces:    %d\n", len(traces))
	fmt.Println("Database:  database.sql")

	return nil
}

func showBaseline(name string) error {
	if err := validateBaselineName(name); err != nil {
		return err
	}

	dir := baselineDirectory(name)
	path := filepath.Join(dir, "baseline.json")

	data, err := os.ReadFile(path)
	if err != nil {
		if os.IsNotExist(err) {
			return fmt.Errorf("baseline %q does not exist", name)
		}
		return err
	}

	var snapshot baselineSnapshot
	if err := json.Unmarshal(data, &snapshot); err != nil {
		return fmt.Errorf("invalid baseline JSON: %w", err)
	}

	if snapshot.SchemaVersion != 1 {
		return fmt.Errorf(
			"unsupported baseline schema version: %d",
			snapshot.SchemaVersion,
		)
	}

	fmt.Println()
	fmt.Println("FailureLab — Baseline")
	fmt.Println(strings.Repeat("─", 60))
	fmt.Printf("Name:      %s\n", snapshot.Name)
	fmt.Printf("Captured:  %s\n", snapshot.CapturedAt.Format(time.RFC3339))
	fmt.Printf("Schema:    %d\n", snapshot.SchemaVersion)
	fmt.Printf("Database:  %s\n", filepath.Join(dir, snapshot.DatabaseDump))
	fmt.Printf("Traces:    %d\n", len(snapshot.Traces))

	printMetricsSummary(snapshot.Metrics)

	fmt.Println("Baseline trace samples:")
	for _, trace := range snapshot.Traces {
		fmt.Printf(
			"  %s | %-10s | %-24s | %8.2f ms | %d spans\n",
			trace.TraceID,
			trace.Service,
			trace.Operation,
			float64(trace.Duration)/float64(time.Millisecond),
			trace.SpanCount,
		)
	}

	fmt.Println()
	return nil
}
