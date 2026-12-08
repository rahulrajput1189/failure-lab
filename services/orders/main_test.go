package main

import (
	"context"
	"encoding/json"
	"fmt"
	"log"
	"net/http"
	"net/http/httptest"
	"os"
	"strings"
	"testing"

	"github.com/jackc/pgx/v5"
)

func TestCreateOrderInvalidJSON(t *testing.T) {
	req := httptest.NewRequest(http.MethodPost, "/orders", nil)
	rec := httptest.NewRecorder()

	createOrder(rec, req, nil)

	if rec.Code != http.StatusBadRequest {
		t.Fatalf("expected status %d, got %d", http.StatusBadRequest, rec.Code)
	}
	if rec.Body.String() != "invalid JSON\n" {
		t.Fatalf("expected invalid JSON error, got %q", rec.Body.String())
	}
}

func TestCreateOrderSuccess(t *testing.T) {
	config := loadConfig()
	db := newDatabasePool(config)
	// ctx := context.Background()
	userRepo := NewUserRepository(db)
	orderRepo := NewOrderRepository(db)
	orderItemRepo := NewOrderItemRepository(db)
	inventoryServer := newTestInventoryServer(t)
	orderService := NewOrderService(db, userRepo, orderRepo, orderItemRepo, inventoryServer.client())

	snapshot := testOrderSnapshot(t, db)
	t.Cleanup(func() {
		cleanupOrdersAfter(t, db, snapshot)
		db.Close()
	})

	body := strings.NewReader(`{"user_id":1,"product_id":1,"quantity":2}`)
	req := httptest.NewRequest(http.MethodPost, "/orders", body)
	req.Header.Set("Content-Type", "application/json")
	rec := httptest.NewRecorder()

	createOrder(rec, req, orderService)

	if rec.Code != http.StatusCreated {
		t.Fatalf("expected status %d, got %d: %s", http.StatusCreated, rec.Code, rec.Body.String())
	}

	var order Order
	if err := json.NewDecoder(rec.Body).Decode(&order); err != nil {
		t.Fatalf("failed to decode response: %v", err)
	}
	if order.UserID != 1 {
		t.Fatalf("expected user ID 1, got %d", order.UserID)
	}
	if order.Status != "PENDING" {
		t.Fatalf("expected status PENDING, got %s", order.Status)
	}
	if order.TotalCents != 200000 {
		t.Fatalf("expected total 200000, got %d", order.TotalCents)
	}

	inventoryServer.mu.Lock()
	remainingStock := inventoryServer.stock[1]
	inventoryServer.mu.Unlock()

	if remainingStock != 8 {
		t.Fatalf("expected inventory stock 8, got %d", remainingStock)
	}
}

func TestCreateOrderInvalidUser(t *testing.T) {
	config := loadConfig()
	db := newDatabasePool(config)
	ctx := context.Background()
	userRepo := NewUserRepository(db)
	orderRepo := NewOrderRepository(db)
	orderItemRepo := NewOrderItemRepository(db)
	inventoryServer := newTestInventoryServer(t)
	orderService := NewOrderService(db, userRepo, orderRepo, orderItemRepo, inventoryServer.client())

	t.Cleanup(func() {
		db.Close()
	})

	var initialOrderCount int
	if err := db.QueryRow(ctx, "SELECT COUNT(*) FROM orders").Scan(&initialOrderCount); err != nil {
		t.Fatalf("failed to count initial orders: %v", err)
	}

	body := strings.NewReader(`{"user_id":999999,"product_id":1,"quantity":1}`)
	req := httptest.NewRequest(http.MethodPost, "/orders", body)
	req.Header.Set("Content-Type", "application/json")
	rec := httptest.NewRecorder()

	createOrder(rec, req, orderService)

	if rec.Code != http.StatusBadRequest {
		t.Fatalf("expected status %d, got %d", http.StatusBadRequest, rec.Code)
	}
	if rec.Body.String() != "invalid user: user 999999 does not exist\n" {
		t.Fatalf("unexpected response: %q", rec.Body.String())
	}

	inventoryServer.mu.Lock()
	remainingStock := inventoryServer.stock[1]
	inventoryServer.mu.Unlock()

	if remainingStock != 10 {
		t.Fatalf("expected inventory stock 10, got %d", remainingStock)
	}

	var orderCount int
	err := db.QueryRow(ctx, "SELECT COUNT(*) FROM orders").Scan(&orderCount)
	if err != nil {
		t.Fatalf("failed to count orders: %v", err)
	}
	if orderCount != initialOrderCount {
		t.Fatalf("expected order count to remain %d, got %d", initialOrderCount, orderCount)
	}
}

func TestCreateOrderInvalidProduct(t *testing.T) {
	config := loadConfig()
	db := newDatabasePool(config)
	// ctx := context.Background()
	userRepo := NewUserRepository(db)
	orderRepo := NewOrderRepository(db)
	orderItemRepo := NewOrderItemRepository(db)
	inventoryServer := newTestInventoryServer(t)
	orderService := NewOrderService(db, userRepo, orderRepo, orderItemRepo, inventoryServer.client())

	t.Cleanup(func() {
		db.Close()
	})

	body := strings.NewReader(`{"user_id":1,"product_id":999999,"quantity":1}`)
	req := httptest.NewRequest(http.MethodPost, "/orders", body)
	req.Header.Set("Content-Type", "application/json")
	rec := httptest.NewRecorder()

	createOrder(rec, req, orderService)

	if rec.Code != http.StatusBadRequest {
		t.Fatalf("expected status %d, got %d", http.StatusBadRequest, rec.Code)
	}
	if rec.Body.String() != "invalid product: product 999999 does not exist\n" {
		t.Fatalf("unexpected response: %q", rec.Body.String())
	}

	inventoryServer.mu.Lock()
	remainingStock := inventoryServer.stock[1]
	inventoryServer.mu.Unlock()

	if remainingStock != 10 {
		t.Fatalf("expected inventory stock 10, got %d", remainingStock)
	}
}

func TestCreateOrderInsufficientStock(t *testing.T) {
	config := loadConfig()
	db := newDatabasePool(config)
	ctx := context.Background()
	userRepo := NewUserRepository(db)
	orderRepo := NewOrderRepository(db)
	orderItemRepo := NewOrderItemRepository(db)
	inventoryServer := newTestInventoryServer(t)
	orderService := NewOrderService(db, userRepo, orderRepo, orderItemRepo, inventoryServer.client())

	t.Cleanup(func() {
		db.Close()
	})

	originalStock := 10
	var initialOrderCount int
	if err := db.QueryRow(ctx, "SELECT COUNT(*) FROM orders").Scan(&initialOrderCount); err != nil {
		t.Fatalf("failed to count initial orders: %v", err)
	}

	body := strings.NewReader(fmt.Sprintf(
		`{"user_id":1,"product_id":1,"quantity":%d}`,
		originalStock+1,
	))
	req := httptest.NewRequest(http.MethodPost, "/orders", body)
	req.Header.Set("Content-Type", "application/json")
	rec := httptest.NewRecorder()

	createOrder(rec, req, orderService)

	if rec.Code != http.StatusBadRequest {
		t.Fatalf("expected status %d, got %d", http.StatusBadRequest, rec.Code)
	}

	expected := fmt.Sprintf(
		"insufficient stock: product %d: requested %d, available %d\n",
		1,
		originalStock+1,
		originalStock,
	)
	if rec.Body.String() != expected {
		t.Fatalf("unexpected response: %q", rec.Body.String())
	}

	inventoryServer.mu.Lock()
	remainingStock := inventoryServer.stock[1]
	inventoryServer.mu.Unlock()

	if remainingStock != originalStock {
		t.Fatalf("expected inventory stock %d, got %d", originalStock, remainingStock)
	}

	var orderCount int
	err := db.QueryRow(ctx, "SELECT COUNT(*) FROM orders").Scan(&orderCount)
	if err != nil {
		t.Fatalf("failed to count orders: %v", err)
	}
	if orderCount != initialOrderCount {
		t.Fatalf("expected order count to remain %d, got %d", initialOrderCount, orderCount)
	}
}

func TestGetOrderSuccess(t *testing.T) {
	config := loadConfig()
	db := newDatabasePool(config)
	ctx := context.Background()
	userRepo := NewUserRepository(db)
	orderRepo := NewOrderRepository(db)
	orderItemRepo := NewOrderItemRepository(db)
	orderService := NewOrderService(db, userRepo, orderRepo, orderItemRepo)

	snapshot := testOrderSnapshot(t, db)
	t.Cleanup(func() {
		ctx := context.Background()

		_, err := db.Exec(
			ctx,
			`DELETE FROM payments
                 WHERE order_id IN (
                     SELECT id FROM orders WHERE id > $1
                 )`,
			snapshot,
		)
		if err != nil {
			t.Errorf("failed to clean test payments: %v", err)
		} else {
			cleanupOrdersAfter(t, db, snapshot)
		}

		db.Close()
	})

	order, err := orderRepo.Create(ctx, 1, "PENDING", 100000)
	if err != nil {
		t.Fatalf("failed to create order: %v", err)
	}

	req := httptest.NewRequest(http.MethodGet, fmt.Sprintf("/orders/%d", order.ID), nil)
	rec := httptest.NewRecorder()

	getOrder(rec, req, orderService)

	if rec.Code != http.StatusOK {
		t.Fatalf("expected status %d, got %d", http.StatusOK, rec.Code)
	}

	var response Order
	if err := json.NewDecoder(rec.Body).Decode(&response); err != nil {
		t.Fatalf("failed to decode response: %v", err)
	}
	if response.ID != order.ID {
		t.Fatalf("expected order ID %d, got %d", order.ID, response.ID)
	}
	if response.UserID != 1 {
		t.Fatalf("expected user ID 1, got %d", response.UserID)
	}
	if response.Status != "PENDING" {
		t.Fatalf("expected status PENDING, got %s", response.Status)
	}
	if response.TotalCents != 100000 {
		t.Fatalf("expected total 100000, got %d", response.TotalCents)
	}
}

func TestGetOrderNotFound(t *testing.T) {
	config := loadConfig()
	db := newDatabasePool(config)
	userRepo := NewUserRepository(db)
	orderRepo := NewOrderRepository(db)
	orderItemRepo := NewOrderItemRepository(db)
	orderService := NewOrderService(db, userRepo, orderRepo, orderItemRepo)

	t.Cleanup(func() {
		db.Close()
	})

	req := httptest.NewRequest(http.MethodGet, "/orders/999999", nil)
	rec := httptest.NewRecorder()

	getOrder(rec, req, orderService)

	if rec.Code != http.StatusNotFound {
		t.Fatalf("expected status %d, got %d", http.StatusNotFound, rec.Code)
	}
	if rec.Body.String() != "order not found\n" {
		t.Fatalf("unexpected response: %q", rec.Body.String())
	}
}

func TestGetOrderInvalidID(t *testing.T) {
	req := httptest.NewRequest(http.MethodGet, "/orders/abc", nil)
	rec := httptest.NewRecorder()

	getOrder(rec, req, nil)

	if rec.Code != http.StatusBadRequest {
		t.Fatalf("expected status %d, got %d", http.StatusBadRequest, rec.Code)
	}
	if rec.Body.String() != "invalid order ID\n" {
		t.Fatalf("unexpected response: %q", rec.Body.String())
	}
}

// TestMain serializes these integration tests against the shared PostgreSQL database.
// The Orders tests clean up rows created after an ID snapshot, so they must not
// overlap with Payment tests that also insert orders.
const testDatabaseAdvisoryLock int64 = 741852963

func TestMain(m *testing.M) {
	conn, err := pgx.Connect(context.Background(), loadConfig().databaseURL())
	if err != nil {
		log.Fatalf("connect to PostgreSQL for test lock: %v", err)
	}

	if _, err := conn.Exec(context.Background(), "SELECT pg_advisory_lock($1)", testDatabaseAdvisoryLock); err != nil {
		_ = conn.Close(context.Background())
		log.Fatalf("acquire test lock: %v", err)
	}

	code := m.Run()
	if _, err := conn.Exec(context.Background(), "SELECT pg_advisory_unlock($1)", testDatabaseAdvisoryLock); err != nil {
		log.Printf("release test lock: %v", err)
		code = 1
	}
	if err := conn.Close(context.Background()); err != nil {
		log.Printf("close test lock connection: %v", err)
		code = 1
	}
	os.Exit(code)
}

func TestCreateOrderOversizedBody(t *testing.T) {
	body := `{"user_id":"` + strings.Repeat("x", 8192)

	req := httptest.NewRequest(
		http.MethodPost,
		"/orders",
		strings.NewReader(body),
	)

	recorder := httptest.NewRecorder()

	createOrder(recorder, req, nil)

	if recorder.Code != http.StatusRequestEntityTooLarge {
		t.Fatalf(
			"expected HTTP 413, got %d",
			recorder.Code,
		)
	}

	if strings.TrimSpace(recorder.Body.String()) !=
		"request body too large" {
		t.Fatalf(
			"unexpected response: %s",
			recorder.Body.String(),
		)
	}
}
