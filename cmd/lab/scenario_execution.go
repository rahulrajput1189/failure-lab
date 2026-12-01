package main

import (
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"time"
)

const scenarioResultSchemaVersion = 1

var activeScenarioSeed int64 = 1
var activeScenarioArtifactDir string

type ScenarioStageResult struct {
	Status     string    `json:"status"`
	StartedAt  time.Time `json:"startedAt"`
	FinishedAt time.Time `json:"finishedAt"`
	DurationMS int64     `json:"durationMs"`
	Error      string    `json:"error,omitempty"`
}

type ScenarioResult struct {
	SchemaVersion int       `json:"schemaVersion"`
	ScenarioID    string    `json:"scenarioId"`
	ScenarioName  string    `json:"scenarioName"`
	Seed          int64     `json:"seed"`
	Status        string    `json:"status"`
	StartedAt     time.Time `json:"startedAt"`
	FinishedAt    time.Time `json:"finishedAt"`
	DurationMS    int64     `json:"durationMs"`
	ArtifactDir   string    `json:"artifactDir"`
	Error         string    `json:"error,omitempty"`
}

func parseScenarioRunArgs(args []string) (string, int64, error) {
	if len(args) == 0 || strings.TrimSpace(args[0]) == "" {
		return "", 0, errors.New("usage: lab run <scenario> [--seed <integer>]")
	}

	id := args[0]
	seed := int64(1)

	for i := 1; i < len(args); i++ {
		if args[i] != "--seed" {
			return "", 0, fmt.Errorf("unknown run option %q; usage: lab run <scenario> [--seed <integer>]", args[i])
		}

		if i+1 >= len(args) {
			return "", 0, errors.New("--seed requires an integer value")
		}

		parsed, err := strconv.ParseInt(args[i+1], 10, 64)
		if err != nil || parsed < 0 {
			return "", 0, fmt.Errorf("invalid seed %q: seed must be a non-negative integer", args[i+1])
		}

		seed = parsed
		i++
	}

	return id, seed, nil
}

func invokeScenarioHandler(handler func() error) (err error) {
	defer func() {
		if recovered := recover(); recovered != nil {
			err = fmt.Errorf("scenario handler panicked: %v", recovered)
		}
	}()

	return handler()
}

func executeScenarioStage(handler func() error) ScenarioStageResult {
	started := time.Now().UTC()
	err := invokeScenarioHandler(handler)
	finished := time.Now().UTC()

	result := ScenarioStageResult{
		Status:     "passed",
		StartedAt:  started,
		FinishedAt: finished,
		DurationMS: finished.Sub(started).Milliseconds(),
	}

	if err != nil {
		result.Status = "failed"
		result.Error = err.Error()
	}

	return result
}

func writeJSONFile(path string, value any) error {
	data, err := json.MarshalIndent(value, "", "  ")
	if err != nil {
		return fmt.Errorf("encode JSON: %w", err)
	}

	data = append(data, '\n')
	tmp := path + ".tmp"

	if err := os.WriteFile(tmp, data, 0o644); err != nil {
		return err
	}

	if err := os.Rename(tmp, path); err != nil {
		_ = os.Remove(tmp)
		return err
	}

	return nil
}

func runScenarioWithOptions(args []string) error {
	id, seed, err := parseScenarioRunArgs(args)
	if err != nil {
		return err
	}

	registered, err := getRegisteredScenario(id)
	if err != nil {
		return err
	}

	if registered.Handler.Reproduce == nil {
		return fmt.Errorf("scenario %q has no reproduction handler", id)
	}

	if registered.Handler.Verify == nil {
		return fmt.Errorf("scenario %q has no verification handler", id)
	}

	id = registered.Manifest.ID

	root := projectRoot()
	started := time.Now().UTC()
	artifactName := fmt.Sprintf("%s-%s-seed-%d", started.Format("20060102T150405.000000000Z"), id, seed)
	artifactDir := filepath.Join(root, ".local", "runs", artifactName)
	activeScenarioArtifactDir = artifactDir

	if err := os.MkdirAll(artifactDir, 0o755); err != nil {
		return fmt.Errorf("create run artifact directory: %w", err)
	}

	result := ScenarioResult{
		SchemaVersion: scenarioResultSchemaVersion,
		ScenarioID:    id,
		ScenarioName:  registered.Manifest.Name,
		Seed:          seed,
		Status:        "failed",
		StartedAt:     started,
		ArtifactDir:   artifactDir,
	}

	logFile, err := os.OpenFile(filepath.Join(artifactDir, "output.log"), os.O_CREATE|os.O_WRONLY|os.O_TRUNC, 0o644)
	if err != nil {
		setupErr := fmt.Errorf("create scenario output log: %w", err)
		_, finalizeErr := finalizeScenarioResult(result, setupErr)
		return finalizeErr
	}

	fmt.Printf("Running scenario: %s\nSeed: %d\nArtifacts: %s\n\n", registered.Manifest.Name, seed, artifactDir)

	originalStdout := os.Stdout
	reader, writer, err := os.Pipe()
	if err != nil {
		setupErr := fmt.Errorf("create stdout capture pipe: %w", err)
		_ = logFile.Close()

		_, finalizeErr := finalizeScenarioResult(result, setupErr)
		return finalizeErr
	}

	os.Stdout = writer
	copyDone := make(chan error, 1)

	go func() {
		_, copyErr := io.Copy(io.MultiWriter(originalStdout, logFile), reader)
		copyDone <- copyErr
	}()

	activeScenarioSeed = seed

	fmt.Println("→ reproducing failure")
	fmt.Println("→ reproducing failure")

	reproduction, verification, runErr := executeAndRecordScenarioStages(
		artifactDir,
		registered.Handler.Reproduce,
		registered.Handler.Verify,
	)

	if reproduction.Status == "failed" {
		runErr = errors.New(reproduction.Error)
	} else if verification.Status == "failed" {
		runErr = errors.New(verification.Error)
	} else {
		result.Status = "passed"
		fmt.Println("\n✓ scenario reproduced and verified")
	}

	if runErr == nil {
		result.Status = "passed"
		fmt.Println("\n✓ scenario reproduced and verified")
	} else {
		fmt.Printf("\n✗ scenario failed: %v\n", runErr)
		result.Error = runErr.Error()
	}

	os.Stdout = originalStdout
	_ = writer.Close()
	copyErr := <-copyDone
	_ = reader.Close()

	if err := logFile.Sync(); err != nil && runErr == nil {
		runErr = fmt.Errorf("sync scenario output log: %w", err)
		result.Status = "failed"
		result.Error = runErr.Error()
	}

	if err := logFile.Close(); err != nil && runErr == nil {
		runErr = fmt.Errorf("close scenario output log: %w", err)
		result.Status = "failed"
		result.Error = runErr.Error()
	}

	if copyErr != nil && runErr == nil {
		runErr = fmt.Errorf("capture scenario output: %w", copyErr)
		result.Status = "failed"
		result.Error = runErr.Error()
	}

	result, finalizeErr := finalizeScenarioResult(result, runErr)

	if finalizeErr != nil {
		runErr = finalizeErr
	}

	fmt.Printf(
		"\nRun status: %s\nResult: %s\n",
		result.Status,
		filepath.Join(artifactDir, "result.json"),
	)

	return runErr
}

func writeScenarioResult(path string, result ScenarioResult) error {
	return writeJSONFile(path, result)
}

func executeAndRecordScenarioStages(
	artifactDir string,
	reproduce func() error,
	verify func() error,
) (ScenarioStageResult, ScenarioStageResult, error) {
	reproduction := executeScenarioStage(reproduce)

	var evidenceErr error

	if err := writeJSONFile(
		filepath.Join(artifactDir, "reproduction.json"),
		reproduction,
	); err != nil {
		evidenceErr = fmt.Errorf("write reproduction result: %w", err)
	}

	var verification ScenarioStageResult

	if reproduction.Status == "passed" {
		fmt.Println("\n→ verifying resulting state")
		verification = executeScenarioStage(verify)
	} else {
		verification = ScenarioStageResult{
			Status: "skipped",
		}
	}

	if err := writeJSONFile(
		filepath.Join(artifactDir, "verification.json"),
		verification,
	); err != nil {
		if evidenceErr != nil {
			evidenceErr = fmt.Errorf("%v; write verification result: %w", evidenceErr, err)
		} else {
			evidenceErr = fmt.Errorf("write verification result: %w", err)
		}
	}

	var stageErr error

	if reproduction.Status == "failed" {
		stageErr = fmt.Errorf("reproduction failed: %s", reproduction.Error)
	} else if verification.Status == "failed" {
		stageErr = fmt.Errorf("verification failed: %s", verification.Error)
	}

	if stageErr != nil && evidenceErr != nil {
		return reproduction, verification, fmt.Errorf("%v; evidence collection failed: %w", stageErr, evidenceErr)
	}

	if evidenceErr != nil {
		return reproduction, verification, evidenceErr
	}

	return reproduction, verification, stageErr
}

func finalizeScenarioResult(
	result ScenarioResult,
	runErr error,
) (ScenarioResult, error) {
	result.FinishedAt = time.Now().UTC()
	result.DurationMS = result.FinishedAt.Sub(result.StartedAt).Milliseconds()

	if runErr != nil {
		result.Status = "failed"
		result.Error = runErr.Error()
	}

	err := writeScenarioResult(
		filepath.Join(result.ArtifactDir, "result.json"),
		result,
	)

	if err != nil {
		if runErr != nil {
			return result, fmt.Errorf(
				"scenario failed: %v; additionally could not write result: %w",
				runErr,
				err,
			)
		}

		result.Status = "failed"
		result.Error = fmt.Sprintf("write scenario result: %v", err)
		return result, err
	}

	return result, runErr
}
