package main

import (
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

func TestParseScenarioRunArgs(t *testing.T) {
	tests := []struct {
		name     string
		args     []string
		wantID   string
		wantSeed int64
		wantErr  bool
	}{
		{name: "default seed", args: []string{"inventory-reservation-leak"}, wantID: "inventory-reservation-leak", wantSeed: 1},
		{name: "explicit seed", args: []string{"inventory-reservation-leak", "--seed", "42"}, wantID: "inventory-reservation-leak", wantSeed: 42},
		{name: "missing scenario", args: nil, wantErr: true},
		{name: "missing seed", args: []string{"scenario", "--seed"}, wantErr: true},
		{name: "negative seed", args: []string{"scenario", "--seed", "-1"}, wantErr: true},
		{name: "noninteger seed", args: []string{"scenario", "--seed", "abc"}, wantErr: true},
		{name: "unknown option", args: []string{"scenario", "--other"}, wantErr: true},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			id, seed, err := parseScenarioRunArgs(tt.args)
			if (err != nil) != tt.wantErr {
				t.Fatalf("error = %v, wantErr %v", err, tt.wantErr)
			}
			if err == nil && (id != tt.wantID || seed != tt.wantSeed) {
				t.Fatalf("got (%q, %d), want (%q, %d)", id, seed, tt.wantID, tt.wantSeed)
			}
		})
	}
}

func TestWriteScenarioResult(t *testing.T) {
	path := filepath.Join(t.TempDir(), "result.json")
	want := ScenarioResult{SchemaVersion: 1, ScenarioID: "example", ScenarioName: "Example", Seed: 7, Status: "passed", StartedAt: time.Date(2026, 1, 2, 3, 4, 5, 0, time.UTC), FinishedAt: time.Date(2026, 1, 2, 3, 4, 6, 0, time.UTC), DurationMS: 1000, ArtifactDir: "/tmp/run"}
	if err := writeScenarioResult(path, want); err != nil {
		t.Fatal(err)
	}
	data, err := os.ReadFile(path)
	if err != nil {
		t.Fatal(err)
	}
	var got ScenarioResult
	if err := json.Unmarshal(data, &got); err != nil {
		t.Fatal(err)
	}
	if got.ScenarioID != want.ScenarioID || got.Seed != want.Seed || got.Status != want.Status || got.DurationMS != want.DurationMS {
		t.Fatalf("unexpected result: %+v", got)
	}
	if !strings.HasSuffix(string(data), "\n") {
		t.Fatal("result JSON must end with a newline")
	}
	if _, err := os.Stat(path + ".tmp"); !os.IsNotExist(err) {
		t.Fatalf("temporary result file should not remain; stat error=%v", err)
	}
}

func TestInvokeScenarioHandlerReturnsHandlerError(t *testing.T) {
	want := "expected handler error"
	err := invokeScenarioHandler(func() error {
		return fmt.Errorf("%s", want)
	})
	if err == nil || err.Error() != want {
		t.Fatalf("got error %v, want %q", err, want)
	}
}

func TestInvokeScenarioHandlerRecoversPanic(t *testing.T) {
	err := invokeScenarioHandler(func() error {
		panic("test panic")
	})
	if err == nil {
		t.Fatal("expected panic to be converted to an error")
	}
	if !strings.Contains(err.Error(), "scenario handler panicked: test panic") {
		t.Fatalf("unexpected error: %v", err)
	}
}

func TestExecuteAndRecordScenarioStages(t *testing.T) {
	tests := []struct {
		name              string
		reproductionError error
		verificationError error
		wantReproStatus   string
		wantVerifyStatus  string
		wantRunError      bool
		wantVerifyCalled  bool
	}{
		{
			name:              "reproduction fails and verification is skipped",
			reproductionError: fmt.Errorf("docker unavailable"),
			wantReproStatus:   "failed",
			wantVerifyStatus:  "skipped",
			wantRunError:      true,
			wantVerifyCalled:  false,
		},
		{
			name:              "verification fails",
			verificationError: fmt.Errorf("expected state not found"),
			wantReproStatus:   "passed",
			wantVerifyStatus:  "failed",
			wantRunError:      true,
			wantVerifyCalled:  true,
		},
		{
			name:             "both stages pass",
			wantReproStatus:  "passed",
			wantVerifyStatus: "passed",
			wantRunError:     false,
			wantVerifyCalled: true,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			artifactDir := t.TempDir()
			verifyCalled := false

			reproduce := func() error {
				return tt.reproductionError
			}

			verify := func() error {
				verifyCalled = true
				return tt.verificationError
			}

			reproduction, verification, err :=
				executeAndRecordScenarioStages(
					artifactDir,
					reproduce,
					verify,
				)

			if (err != nil) != tt.wantRunError {
				t.Fatalf("run error = %v, want error %v", err, tt.wantRunError)
			}

			if reproduction.Status != tt.wantReproStatus {
				t.Fatalf(
					"reproduction status = %q, want %q",
					reproduction.Status,
					tt.wantReproStatus,
				)
			}

			if verification.Status != tt.wantVerifyStatus {
				t.Fatalf(
					"verification status = %q, want %q",
					verification.Status,
					tt.wantVerifyStatus,
				)
			}

			if verifyCalled != tt.wantVerifyCalled {
				t.Fatalf(
					"verify called = %v, want %v",
					verifyCalled,
					tt.wantVerifyCalled,
				)
			}

			for _, file := range []struct {
				name string
				want ScenarioStageResult
			}{
				{
					name: "reproduction.json",
					want: reproduction,
				},
				{
					name: "verification.json",
					want: verification,
				},
			} {
				path := filepath.Join(artifactDir, file.name)

				data, err := os.ReadFile(path)
				if err != nil {
					t.Fatalf("read %s: %v", file.name, err)
				}

				var got ScenarioStageResult
				if err := json.Unmarshal(data, &got); err != nil {
					t.Fatalf("decode %s: %v", file.name, err)
				}

				if got.Status != file.want.Status {
					t.Errorf(
						"%s status = %q, want %q",
						file.name,
						got.Status,
						file.want.Status,
					)
				}
			}
		})
	}
}

func TestFinalizeScenarioResult(t *testing.T) {
	t.Run("writes failed result when run fails", func(t *testing.T) {
		artifactDir := t.TempDir()

		runErr := fmt.Errorf("docker unavailable")

		result := ScenarioResult{
			SchemaVersion: 1,
			ScenarioID:    "test-scenario",
			ScenarioName:  "Test Scenario",
			Seed:          42,
			Status:        "passed",
			StartedAt:     time.Now().UTC().Add(-time.Second),
			ArtifactDir:   artifactDir,
		}

		finalized, err := finalizeScenarioResult(result, runErr)
		if err == nil {
			t.Fatal("expected run error")
		}

		if finalized.Status != "failed" {
			t.Fatalf("status = %q, want failed", finalized.Status)
		}

		if finalized.Error != runErr.Error() {
			t.Fatalf("error = %q, want %q", finalized.Error, runErr.Error())
		}

		data, err := os.ReadFile(filepath.Join(artifactDir, "result.json"))
		if err != nil {
			t.Fatal(err)
		}

		var saved ScenarioResult
		if err := json.Unmarshal(data, &saved); err != nil {
			t.Fatal(err)
		}

		if saved.Status != "failed" || saved.Error != runErr.Error() {
			t.Fatalf("saved result = %+v", saved)
		}
	})

	t.Run("writes passed result when run succeeds", func(t *testing.T) {
		artifactDir := t.TempDir()

		result := ScenarioResult{
			SchemaVersion: 1,
			ScenarioID:    "test-scenario",
			ScenarioName:  "Test Scenario",
			Seed:          42,
			Status:        "passed",
			StartedAt:     time.Now().UTC().Add(-time.Second),
			ArtifactDir:   artifactDir,
		}

		finalized, err := finalizeScenarioResult(result, nil)
		if err != nil {
			t.Fatal(err)
		}

		if finalized.Status != "passed" {
			t.Fatalf("status = %q, want passed", finalized.Status)
		}

		if finalized.FinishedAt.IsZero() {
			t.Fatal("FinishedAt should be set")
		}

		if finalized.DurationMS < 0 {
			t.Fatalf("DurationMS = %d, want non-negative", finalized.DurationMS)
		}

		if _, err := os.Stat(filepath.Join(artifactDir, "result.json")); err != nil {
			t.Fatalf("result.json not written: %v", err)
		}
	})
}
