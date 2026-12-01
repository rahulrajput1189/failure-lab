package main

import (
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
)

func runFundamentalExperiment(number, action string) error {
	root := projectRoot()
	dir := filepath.Dir(fundamentalEvidencePath(number))

	cmd := exec.Command(
		"python3",
		filepath.Join(root, "scripts", "fundamental_experiments.py"),
		action,
		number,
		fmt.Sprintf("%d", activeScenarioSeed),
		dir,
	)

	cmd.Dir = root
	cmd.Stdout = os.Stdout
	cmd.Stderr = os.Stdout

	return cmd.Run()
}

func init() {

	scenarios["003-fundamentals-state-loss-on-restart"] = Scenario{
		Name:        "003-fundamentals-state-loss-on-restart",
		Description: "State persistence across service restart",
		Reproduce: func() error {
			return runFundamentalExperiment("003", "reproduce")
		},
		Verify: func() error {
			return runFundamentalExperiment("003", "verify")
		},
	}

	scenarios["004-fundamentals-concurrency-race-condition"] = Scenario{
		Name:        "004-fundamentals-concurrency-race-condition",
		Description: "Concurrent inventory reservations",
		Reproduce: func() error {
			return runFundamentalExperiment("004", "reproduce")
		},
		Verify: func() error {
			return runFundamentalExperiment("004", "verify")
		},
	}

	scenarios["005-fundamentals-duplicate-side-effects"] = Scenario{
		Name:        "005-fundamentals-duplicate-side-effects",
		Description: "Duplicate order creation side effects",
		Reproduce: func() error {
			return runFundamentalExperiment("005", "reproduce")
		},
		Verify: func() error {
			return runFundamentalExperiment("005", "verify")
		},
	}

	scenarios["006-fundamentals-unbounded-request-duration"] = Scenario{
		Name:        "006-fundamentals-unbounded-request-duration",
		Description: "Missing downstream request deadline",
		Reproduce: func() error {
			return runFundamentalExperiment("006", "reproduce")
		},
		Verify: func() error {
			return runFundamentalExperiment("006", "verify")
		},
	}

	scenarios["007-fundamentals-dependency-failure-crash"] = Scenario{
		Name:        "007-fundamentals-dependency-failure-crash",
		Description: "Downstream dependency failure isolation",
		Reproduce: func() error {
			return runFundamentalExperiment("007", "reproduce")
		},
		Verify: func() error {
			return runFundamentalExperiment("007", "verify")
		},
	}

	scenarios["009-fundamentals-unreproducible-failures"] = Scenario{
		Name:        "009-fundamentals-unreproducible-failures",
		Description: "Seeded workload reproducibility",
		Reproduce: func() error {
			return runFundamentalExperiment("009", "reproduce")
		},
		Verify: func() error {
			return runFundamentalExperiment("009", "verify")
		},
	}

	scenarios["010-fundamentals-broken-deployment"] = Scenario{
		Name:        "010-fundamentals-broken-deployment",
		Description: "Invalid deployment and recovery",
		Reproduce: func() error {
			return runFundamentalExperiment("010", "reproduce")
		},
		Verify: func() error {
			return runFundamentalExperiment("010", "verify")
		},
	}
}
