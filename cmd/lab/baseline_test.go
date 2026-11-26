package main

import "testing"

func TestValidateBaselineName(t *testing.T) {
	valid := []string{
		"healthy",
		"healthy-before-failure",
		"baseline_2026",
		"Baseline123",
	}

	for _, name := range valid {
		if err := validateBaselineName(name); err != nil {
			t.Errorf("expected %q to be valid: %v", name, err)
		}
	}

	invalid := []string{
		"",
		"../escape",
		"one/two",
		"two words",
		".hidden",
		"-invalid",
		"this-name-is-far-too-long-to-be-accepted-as-a-valid-baseline-name-because-it-exceeds-sixty-four-characters",
	}

	for _, name := range invalid {
		if err := validateBaselineName(name); err == nil {
			t.Errorf("expected %q to be invalid", name)
		}
	}
}

func TestBaselineDirectory(t *testing.T) {
	got := baselineDirectory("healthy")
	if got == "" {
		t.Fatal("expected a baseline directory")
	}
}
