package httpboundary

import (
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

const maxBody = 4096

type orderInput struct {
	UserID    int64 `json:"user_id"`
	ProductID int64 `json:"product_id"`
	Quantity  int64 `json:"quantity"`
}

func unsafeHandler(w http.ResponseWriter, r *http.Request) {
	var input orderInput

	if err := json.NewDecoder(r.Body).Decode(&input); err != nil {
		http.Error(w, "invalid JSON", http.StatusBadRequest)
		return
	}

	w.WriteHeader(http.StatusOK)
}

func safeHandler(w http.ResponseWriter, r *http.Request) {
	r.Body = http.MaxBytesReader(w, r.Body, maxBody)

	decoder := json.NewDecoder(r.Body)
	decoder.DisallowUnknownFields()

	reject := func(err error) {
		var limitError *http.MaxBytesError

		if errors.As(err, &limitError) {
			http.Error(w, "request too large", http.StatusRequestEntityTooLarge)
			return
		}

		http.Error(w, "invalid request", http.StatusBadRequest)
	}

	var input orderInput

	if err := decoder.Decode(&input); err != nil {
		reject(err)
		return
	}

	if err := decoder.Decode(new(any)); err != io.EOF {
		reject(err)
		return
	}

	if input.UserID <= 0 ||
		input.ProductID <= 0 ||
		input.Quantity <= 0 {

		http.Error(w, "invalid fields", http.StatusBadRequest)
		return
	}

	w.WriteHeader(http.StatusOK)
}

func execute(handler http.HandlerFunc, body string) int {
	request := httptest.NewRequest(
		http.MethodPost,
		"/orders",
		strings.NewReader(body),
	)

	response := httptest.NewRecorder()

	handler(response, request)

	return response.Code
}

func TestInputDiagnosis(t *testing.T) {
	valid := `{"user_id":1,"product_id":1,"quantity":1}`

	cases := []struct {
		name         string
		body         string
		unsafeStatus int
		safeStatus   int
	}{
		{"valid", valid, 200, 200},
		{"malformed", "{", 400, 400},
		{"empty", "", 400, 400},
		{"missing fields", `{}`, 200, 400},
		{"negative quantity",
			`{"user_id":1,"product_id":1,"quantity":-1}`,
			200, 400},
		{"unknown field",
			`{"user_id":1,"product_id":1,"quantity":1,"admin":true}`,
			200, 400},
		{"trailing JSON", valid + `{}`, 200, 400},
		{"oversized body",
			valid + strings.Repeat(" ", 1024*1024),
			200, 413},
	}

	fmt.Println("\n=== HTTP INPUT DIAGNOSIS ===")
	fmt.Printf("%-22s %10s %10s\n", "INPUT", "UNSAFE", "SAFE")

	for _, c := range cases {
		before := execute(unsafeHandler, c.body)
		after := execute(safeHandler, c.body)

		fmt.Printf("%-22s %10d %10d\n", c.name, before, after)

		if before != c.unsafeStatus || after != c.safeStatus {
			t.Errorf(
				"%s: got %d/%d; expected %d/%d",
				c.name, before, after,
				c.unsafeStatus, c.safeStatus,
			)
		}
	}
}

func BenchmarkRequestBody(b *testing.B) {
	for _, size := range []int{1024, 65536, 1048576} {
		body := `{"user_id":1,"product_id":1,"quantity":1,"extra":"` +
			strings.Repeat("x", size) + `"}`

		handlers := []struct {
			name    string
			handler http.HandlerFunc
		}{
			{"unsafe", unsafeHandler},
			{"safe", safeHandler},
		}

		for _, h := range handlers {
			b.Run(fmt.Sprintf("%s/%d", h.name, size),
				func(b *testing.B) {
					b.ReportAllocs()
					b.ResetTimer()

					for i := 0; i < b.N; i++ {
						execute(h.handler, body)
					}
				})
		}
	}
}
