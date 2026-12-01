package main

import (
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
)

func main() {
	if len(os.Args) < 2 {
		usage()
		os.Exit(1)
	}

	command := os.Args[1]
	args := os.Args[2:]

	switch command {

	case "load":
		if err := runLoad(args); err != nil {
			fmt.Fprintf(os.Stderr, "load failed: %v\n", err)
			os.Exit(1)
		}

	case "run":
		if err := runScenarioWithOptions(args); err != nil {
			fmt.Printf("✗ %v\n", err)
			os.Exit(1)
		}

	case "break":
		if err := runBreak(args); err != nil {
			fmt.Fprintf(os.Stderr, "break failed: %v\n", err)
			os.Exit(1)
		}

	case "heal":
		if err := runHeal(args); err != nil {
			fmt.Fprintf(os.Stderr, "heal failed: %v\n", err)
			os.Exit(1)
		}

	case "up":
		run("docker", "compose", "-f", composeFile(), "up", "-d")

	case "down":
		run("docker", "compose", "-f", composeFile(), "down")

	case "status":
		run("docker", "compose", "-f", composeFile(), "ps")

	case "logs":
		run("docker", "compose", "-f", composeFile(), "logs", "-f", "--tail=100")

	case "reset":
		reset()

	case "catalog":
		if err := runScenarioCatalog(args); err != nil {
			fmt.Fprintf(os.Stderr, "catalog failed: %v\n", err)
			os.Exit(1)
		}

	case "scenarios":
		if len(args) != 0 {
			fmt.Println("usage: lab scenarios")
			os.Exit(1)
		}
		if err := listRegisteredScenarios(); err != nil {
			fmt.Printf("✗ could not load scenario registry: %v\n", err)
			os.Exit(1)
		}

	case "verify":
		if len(args) != 1 {
			fmt.Println("usage: lab verify <scenario>")
			os.Exit(1)
		}

		registered, err := getRegisteredScenario(args[0])
		if err != nil {
			fmt.Printf("✗ %v\n", err)
			os.Exit(1)
		}

		if registered.Handler.Verify == nil {
			fmt.Printf(
				"scenario %q does not support verification\n",
				registered.Manifest.ID,
			)
			os.Exit(1)
		}

		if err := registered.Handler.Verify(); err != nil {
			fmt.Printf("\n✗ verification failed: %v\n", err)
			os.Exit(1)
		}

	case "reproduce":
		if len(args) != 1 {
			fmt.Println("usage: lab reproduce <scenario>")
			os.Exit(1)
		}

		registered, err := getRegisteredScenario(args[0])
		if err != nil {
			fmt.Printf("✗ %v\n", err)
			os.Exit(1)
		}

		if registered.Handler.Reproduce == nil {
			fmt.Printf(
				"scenario %q does not support reproduction\n",
				registered.Manifest.ID,
			)
			os.Exit(1)
		}

		if err := registered.Handler.Reproduce(); err != nil {
			fmt.Printf("\n✗ reproduction failed: %v\n", err)
			os.Exit(1)
		}

	case "metrics":
		if err := runMetricsSummary(args); err != nil {
			fmt.Printf("✗ %v\n", err)
			os.Exit(1)
		}

	case "baseline":

		if err := runBaseline(args); err != nil {

			fmt.Printf("✗ %v\n", err)

			os.Exit(1)

		}

	case "traces":
		if err := runTracesSummary(args); err != nil {
			fmt.Printf("✗ %v\n", err)
			os.Exit(1)
		}

	default:
		fmt.Printf("unknown command: %s\n\n", command)
		usage()
		os.Exit(1)
	}
}

func projectRoot() string {
	dir, err := os.Getwd()
	if err != nil {
		fmt.Printf("could not determine current directory: %v\n", err)
		os.Exit(1)
	}

	for {
		marker := filepath.Join(dir, ".failurelab")

		if _, err := os.Stat(marker); err == nil {
			return dir
		}

		parent := filepath.Dir(dir)
		if parent == dir {
			break
		}

		dir = parent
	}

	fmt.Println("could not find FailureLab project")
	fmt.Println("Run lab from inside a FailureLab project.")
	os.Exit(1)

	return ""
}

func composeFile() string {
	return filepath.Join(projectRoot(), "compose.yaml")
}

func runShell(command string) {
	fmt.Printf("→ %s\n\n", command)

	cmd := exec.Command("sh", "-c", command)
	cmd.Stdout = os.Stdout
	cmd.Stderr = os.Stderr
	cmd.Stdin = os.Stdin

	if err := cmd.Run(); err != nil {
		fmt.Printf("\n✗ command failed: %v\n", err)
		os.Exit(1)
	}
}

func reset() {
	root := projectRoot()
	compose := composeFile()

	fmt.Println("→ resetting FailureLab")

	run(
		"docker",
		"compose",
		"-f",
		compose,
		"exec",
		"-T",
		"redis",
		"redis-cli",
		"FLUSHALL",
	)

	resetDB := filepath.Join(root, "scripts", "reset-db.sql")

	runShell(fmt.Sprintf(
		"cat %s | docker compose -f %s exec -T postgres psql -U lab -d failurelab",
		resetDB,
		compose,
	))

	migrate := filepath.Join(root, "scripts", "migrate.sh")
	runShell(migrate)

	seed := filepath.Join(root, "scripts", "seed.sh")
	runShell(seed)

	fmt.Println("✓ Redis cleared")
	fmt.Println("✓ PostgreSQL reset")
	fmt.Println("✓ PostgreSQL migrated")
	fmt.Println("✓ PostgreSQL seeded")
	fmt.Println("✓ FailureLab reset")
}

func run(name string, args ...string) {
	fmt.Printf("→ %s %s\n\n", name, strings.Join(args, " "))

	cmd := exec.Command(name, args...)
	cmd.Stdout = os.Stdout
	cmd.Stderr = os.Stderr
	cmd.Stdin = os.Stdin

	if err := cmd.Run(); err != nil {
		fmt.Printf("\n✗ command failed: %v\n", err)
		os.Exit(1)
	}
}

func usage() {
	fmt.Print(`
FailureLab

Usage:
  lab <command>

Commands:
  load list|run <profile>         List or run k6 load profiles
  break <config-file>             Apply and verify a saved fault configuration
  heal <config-file>              Clear and verify a saved fault configuration
  up                              Start local infrastructure
  down                            Stop local infrastructure
  status                          Show container status
  logs                            Follow container logs
  reset                           Reset disposable application state
  catalog [category]              List the complete scenario catalog
  scenarios                       List available failure scenarios
  verify <scenario>               Verify a scenario
  reproduce <scenario>            Reproduce a failure scenario
  metrics                         Show service metrics summary
  traces                          Show distributed trace summary
  baseline <record|show> <name>   Record or inspect a baseline
`)
}

func runScenario(id string) error {
	registered, err := getRegisteredScenario(id)
	if err != nil {
		return err
	}

	fmt.Printf("Running scenario: %s\n", registered.Manifest.Name)

	if registered.Handler.Reproduce == nil {
		return fmt.Errorf("scenario %q has no reproduction handler", id)
	}
	if registered.Handler.Verify == nil {
		return fmt.Errorf("scenario %q has no verification handler", id)
	}

	fmt.Println("\n→ reproducing failure")
	if err := registered.Handler.Reproduce(); err != nil {
		return fmt.Errorf("reproduction failed: %w", err)
	}

	fmt.Println("\n→ verifying resulting state")
	if err := registered.Handler.Verify(); err != nil {
		return fmt.Errorf("verification failed: %w", err)
	}

	fmt.Println("\n✓ scenario reproduced and verified")
	return nil
}
