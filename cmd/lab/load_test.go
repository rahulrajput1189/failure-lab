package main

import "testing"

func TestLoadProfiles(t *testing.T) {
	for _, p := range loadProfiles {
		if !validLoadProfile(p) {
			t.Fatalf("registered profile rejected: %s", p)
		}
	}
	for _, p := range []string{"", "../smoke", "unknown", "SMOKE"} {
		if validLoadProfile(p) {
			t.Fatalf("invalid profile accepted: %q", p)
		}
	}
}

func TestLoadRejectsInvalidArguments(t *testing.T) {
	for _, args := range [][]string{
		nil, {"run"}, {"list", "extra"}, {"run", "../smoke"},
	} {
		if err := runLoad(args); err == nil {
			t.Fatalf("expected error for %v", args)
		}
	}
}
