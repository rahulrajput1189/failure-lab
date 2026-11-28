package main

import (
	"path/filepath"
	"reflect"
	"testing"
)

func TestHealRejectsInvalidArguments(t *testing.T) {
	for _, args := range [][]string{nil, {""}, {"a", "b"}} {
		if _, err := healCommand("/project", args); err == nil {
			t.Fatalf("expected error for %q", args)
		}
	}
}

func TestHealCommand(t *testing.T) {
	config := "configs/experiments/inventory-slow.json"
	absolute, err := filepath.Abs(config)
	if err != nil {
		t.Fatal(err)
	}
	cmd, err := healCommand("/project", []string{config})
	if err != nil {
		t.Fatal(err)
	}
	want := []string{
		"python3",
		filepath.Join("/project", "scripts", "fault_config.py"),
		"clear",
		absolute,
	}
	if !reflect.DeepEqual(cmd.Args, want) {
		t.Fatalf("got %q, want %q", cmd.Args, want)
	}
}
