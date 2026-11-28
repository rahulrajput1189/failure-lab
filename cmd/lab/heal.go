package main

import (
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
)

func healCommand(root string, args []string) (*exec.Cmd, error) {
	if len(args) != 1 || args[0] == "" {
		return nil, fmt.Errorf("usage: ./bin/lab heal <config-file>")
	}
	config, err := filepath.Abs(args[0])
	if err != nil {
		return nil, fmt.Errorf("resolve config path: %w", err)
	}
	cmd := exec.Command(
		"python3",
		filepath.Join(root, "scripts", "fault_config.py"),
		"clear",
		config,
	)
	cmd.Stdout = os.Stdout
	cmd.Stderr = os.Stderr
	return cmd, nil
}

func runHeal(args []string) error {
	if len(args) != 1 || args[0] == "" {
		return fmt.Errorf("usage: ./bin/lab heal <config-file>")
	}
	cmd, err := healCommand(projectRoot(), args)
	if err != nil {
		return err
	}
	if err := cmd.Run(); err != nil {
		return fmt.Errorf("fault cleanup or verification failed: %w", err)
	}
	fmt.Println("Fault cleared and cleanup verified.")
	return nil
}
