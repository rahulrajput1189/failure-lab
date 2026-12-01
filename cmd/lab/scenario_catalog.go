package main

import (
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
)

type CatalogEntry struct {
	Number   string `json:"number"`
	Level    int    `json:"level"`
	Category string `json:"category"`
	ID       string `json:"id"`
	Name     string `json:"name"`
	Status   string `json:"status"`
}

func readScenarioCatalog() ([]CatalogEntry, error) {
	data, err := os.ReadFile(filepath.Join(
		projectRoot(), "scenarios", "catalog.json",
	))
	if err != nil {
		return nil, err
	}

	var entries []CatalogEntry
	if err := json.Unmarshal(data, &entries); err != nil {
		return nil, err
	}
	return entries, validateScenarioCatalog(entries)
}

func validateScenarioCatalog(entries []CatalogEntry) error {
	categories := []string{
		"fundamentals", "database", "api", "cache",
		"queue", "distributed", "scale", "security",
		"production", "judgment",
	}

	if len(entries) != 100 {
		return fmt.Errorf("expected 100 catalog entries")
	}

	seen := make(map[string]bool)
	for i, entry := range entries {
		number := fmt.Sprintf("%03d", i+1)
		level := i/10 + 1
		category := categories[level-1]
		prefix := number + "-" + category + "-"

		if entry.Number != number ||
			entry.Level != level ||
			entry.Category != category {
			return fmt.Errorf("invalid catalog sequence: %s", entry.ID)
		}

		if len(entry.ID) <= len(prefix) ||
			entry.ID[:len(prefix)] != prefix ||
			!scenarioIDPattern.MatchString(entry.ID) ||
			seen[entry.ID] {
			return fmt.Errorf("invalid catalog ID: %s", entry.ID)
		}

		seen[entry.ID] = true
	}
	return nil
}

func runScenarioCatalog(args []string) error {
	if len(args) > 1 {
		return fmt.Errorf("usage: lab catalog [category]")
	}

	entries, err := readScenarioCatalog()
	if err != nil {
		return err
	}

	registered, err := loadScenarioRegistry()
	if err != nil {
		return err
	}

	available := make(map[string]bool)
	for _, scenario := range registered {
		available[scenario.Manifest.ID] =
			scenario.Handler.Reproduce != nil &&
				scenario.Handler.Verify != nil
	}

	count := 0
	for _, entry := range entries {
		if len(args) == 1 && args[0] != entry.Category {
			continue
		}

		status := "PLANNED"
		if available[entry.ID] {
			status = "REGISTERED"
		}

		fmt.Printf("%-12s %s\n", status, entry.ID)
		count++
	}

	if count == 0 {
		return fmt.Errorf("unknown category")
	}

	fmt.Printf("\nCatalog entries: %d\n", count)
	return nil
}
