package main

import (
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"time"
)

type fundamentalObservation struct {
	Name       string `json:"name"`
	Status     int    `json:"status"`
	Body       string `json:"body"`
	RequestID  string `json:"requestId"`
	DurationMS int64  `json:"durationMs"`
}

type fundamentalEvidence struct {
	Number       string                   `json:"number"`
	Seed         int64                    `json:"seed"`
	Observations []fundamentalObservation `json:"observations"`
}

func fundamentalRequest(
	name, method, url, body string,
) (fundamentalObservation, error) {
	result := fundamentalObservation{Name: name}

	client := &http.Client{
		Timeout: 8 * time.Second,
		CheckRedirect: func(
			req *http.Request,
			via []*http.Request,
		) error {
			return http.ErrUseLastResponse
		},
	}

	req, err := http.NewRequest(
		method, url, strings.NewReader(body),
	)
	if err != nil {
		return result, err
	}

	req.Header.Set("Content-Type", "application/json")

	started := time.Now()
	resp, err := client.Do(req)
	if err != nil {
		return result, err
	}
	defer resp.Body.Close()

	data, err := io.ReadAll(
		io.LimitReader(resp.Body, 4096),
	)
	if err != nil {
		return result, err
	}

	result.Status = resp.StatusCode
	result.Body = strings.TrimSpace(string(data))
	result.RequestID = resp.Header.Get("X-Request-ID")
	result.DurationMS = time.Since(started).Milliseconds()

	fmt.Printf(
		"%s: HTTP %d (%dms)\n",
		name, result.Status, result.DurationMS,
	)

	return result, nil
}

func fundamentalEvidencePath(number string) string {
	dir := activeScenarioArtifactDir

	if dir == "" {
		dir = filepath.Join(
			projectRoot(), ".local",
			"fundamental-evidence", number,
		)
	}

	return filepath.Join(dir, "observations.json")
}

func reproduceFundamental(number string) error {
	if number == "001" {
		return runScenario001("reproduce")
	}

	evidence := fundamentalEvidence{
		Number: number,
		Seed:   activeScenarioSeed,
	}

	probe := func(name, method, url, body string) error {
		observation, err := fundamentalRequest(
			name, method, url, body,
		)
		if err != nil {
			return fmt.Errorf("%s: %w", name, err)
		}

		evidence.Observations = append(
			evidence.Observations, observation,
		)
		return nil
	}

	orders := "http://localhost:8081"
	gateway := "http://localhost:8080"

	if err := probe(
		"health-before", "GET",
		orders+"/health", "",
	); err != nil {
		return err
	}

	if evidence.Observations[0].Status != 200 {
		return fmt.Errorf("Orders is not healthy before experiment")
	}

	switch number {
	case "001":
		payloads := []string{
			"{",
			"[1,2,3]",
			`{"quantity":"invalid"}`,
			`{"user_id":`,
			"",
		}

		for i, payload := range payloads {
			if err := probe(
				fmt.Sprintf("malformed-%d", i+1),
				"POST", gateway+"/orders", payload,
			); err != nil {
				return err
			}
		}

	case "002":
		// Bounded experiment: maximum payload is 1 MiB.
		// Malformed input cannot create an order.
		for _, size := range []int{1024, 65536, 1048576} {
			payload := `{"invalid":"` +
				strings.Repeat("x", size)

			if err := probe(
				fmt.Sprintf("body-%d-bytes", len(payload)),
				"POST", orders+"/orders", payload,
			); err != nil {
				return err
			}
		}

	case "008":
		if err := probe(
			"invalid-json", "POST",
			orders+"/orders", "{",
		); err != nil {
			return err
		}

		if err := probe(
			"invalid-order-id", "GET",
			orders+"/orders/not-a-number", "",
		); err != nil {
			return err
		}

		if err := probe(
			"gateway-invalid-order-id", "GET",
			gateway+"/orders/not-a-number", "",
		); err != nil {
			return err
		}

	default:
		return fmt.Errorf("unsupported scenario %s", number)
	}

	if err := probe(
		"health-after", "GET",
		orders+"/health", "",
	); err != nil {
		return err
	}

	path := fundamentalEvidencePath(number)

	if err := os.MkdirAll(
		filepath.Dir(path), 0755,
	); err != nil {
		return err
	}

	return writeJSONFile(path, evidence)
}

func verifyFundamental(number string) error {
	if number == "001" {
		return runScenario001("verify")
	}

	data, err := os.ReadFile(
		fundamentalEvidencePath(number),
	)
	if err != nil {
		return err
	}

	var evidence fundamentalEvidence
	if err := json.Unmarshal(data, &evidence); err != nil {
		return err
	}

	expected := map[string]int{
		"001": 7,
		"002": 5,
		"008": 5,
	}

	observations := evidence.Observations

	if evidence.Number != number ||
		len(observations) != expected[number] {
		return fmt.Errorf("incomplete or incorrect evidence")
	}

	first := observations[0]
	last := observations[len(observations)-1]

	if first.Name != "health-before" ||
		last.Name != "health-after" ||
		first.Status != 200 ||
		last.Status != 200 {
		return fmt.Errorf("service health invariant failed")
	}

	for _, item := range observations[1 : len(observations)-1] {
		if item.Status != 400 &&
			!(number == "002" && item.Status == 413) {
			return fmt.Errorf(
				"%s: unexpected HTTP %d",
				item.Name, item.Status,
			)
		}
	}

	finding := ""

	switch number {
	case "001":
		finding = "FAILURE PREVENTED: malformed input rejected; service remains healthy"

	case "002":
		largest := observations[len(observations)-2]

		if largest.Status == 413 {
			finding = "BODY LIMIT OBSERVED: oversized request rejected"
		} else {
			finding = "BODY LIMIT NOT DEMONSTRATED: oversized malformed body returned HTTP 400"
		}

	case "008":
		complete := true

		for _, item := range observations[1 : len(observations)-1] {
			if item.RequestID == "" || item.Body == "" {
				complete = false
			}
		}

		if complete {
			finding = "BASIC ERROR CONTRACT PRESENT: messages and request IDs available"
		} else {
			finding = "ERROR CONTRACT GAP: missing message or request ID"
		}
	}

	fmt.Println(finding)

	return writeJSONFile(
		filepath.Join(
			filepath.Dir(fundamentalEvidencePath(number)),
			"finding.json",
		),
		map[string]any{
			"number":             number,
			"finding":            finding,
			"serviceHealthy":     true,
			"experimentVerified": true,
		},
	)
}

func init() {

	scenarios["001-fundamentals-malformed-input-crash"] = Scenario{
		Name:        "001-fundamentals-malformed-input-crash",
		Description: "Malformed JSON handling and service survival",
		Reproduce: func() error {
			return reproduceFundamental("001")
		},
		Verify: func() error {
			return verifyFundamental("001")
		},
	}

	scenarios["002-fundamentals-unbounded-resource-consumption"] = Scenario{
		Name:        "002-fundamentals-unbounded-resource-consumption",
		Description: "Oversized request body handling",
		Reproduce: func() error {
			return reproduceFundamental("002")
		},
		Verify: func() error {
			return verifyFundamental("002")
		},
	}

	scenarios["008-fundamentals-non-actionable-errors"] = Scenario{
		Name:        "008-fundamentals-non-actionable-errors",
		Description: "Actionable errors and request correlation",
		Reproduce: func() error {
			return reproduceFundamental("008")
		},
		Verify: func() error {
			return verifyFundamental("008")
		},
	}
}

func runScenario001(action string) error {
	directory := filepath.Dir(fundamentalEvidencePath("001"))

	cmd := exec.Command(
		"python3",
		filepath.Join(projectRoot(), "scripts", "scenario_001.py"),
		action,
		directory,
	)

	cmd.Env = append(
		os.Environ(),
		fmt.Sprintf("FAILURELAB_SEED=%d", activeScenarioSeed),
	)

	cmd.Stdout = os.Stdout
	cmd.Stderr = os.Stderr

	return cmd.Run()
}
