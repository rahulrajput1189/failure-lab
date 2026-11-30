package main

import (
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
)

var loadProfiles = []string{
	"smoke", "normal", "normal-orders", "heavy", "spike", "sustained",
}

func validLoadProfile(name string) bool {
	for _, p := range loadProfiles {
		if p == name {
			return true
		}
	}
	return false
}

func runLoad(args []string) error {
	if len(args) == 1 && args[0] == "list" {
		for _, p := range loadProfiles {
			fmt.Println(p)
		}
		return nil
	}
	if len(args) != 2 || args[0] != "run" {
		return fmt.Errorf("usage: lab load list | lab load run <profile>")
	}
	if !validLoadProfile(args[1]) {
		return fmt.Errorf("unknown load profile %q; use lab load list", args[1])
	}

	root := projectRoot()
	cmd := exec.Command("python3",
		filepath.Join(root, "scripts", "load_runner.py"), args[1])
	cmd.Dir = root
	cmd.Stdout = os.Stdout
	cmd.Stderr = os.Stderr
	cmd.Stdin = os.Stdin
	if err := cmd.Run(); err != nil {
		return fmt.Errorf("profile %s: %w", args[1], err)
	}
	return nil
}
