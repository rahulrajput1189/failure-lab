package main

import (
	"path/filepath"
	"reflect"
	"testing"
)

func TestBreakRejectsInvalidArguments(t *testing.T) {
	for _, args := range [][]string{nil, {""}, {"a", "b"}} {
		if _, err := breakCommand("/project", args); err == nil {
			t.Fatalf("expected error for %q", args)
		}
	}
}

func TestBreakCommand(t *testing.T) {
	config := "configs/experiments/inventory-slow.json"
	absolute, err := filepath.Abs(config)
	if err != nil {
		t.Fatal(err)
	}
	cmd, err := breakCommand("/project", []string{config})
	if err != nil {
		t.Fatal(err)
	}
	want := []string{
		"python3",
		filepath.Join("/project", "scripts", "fault_config.py"),
		"apply",
		absolute,
	}
	if !reflect.DeepEqual(cmd.Args, want) {
		t.Fatalf("got %q, want %q", cmd.Args, want)
	}
}
