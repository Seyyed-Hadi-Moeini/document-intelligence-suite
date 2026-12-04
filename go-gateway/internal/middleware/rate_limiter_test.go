package middleware

import (
	"net/http"
	"net/http/httptest"
	"testing"
	"time"

	"github.com/gin-gonic/gin"
)

func TestRateLimiter_Allow(t *testing.T) {
	gin.SetMode(gin.TestMode)
	limiter := NewRateLimiter(10)

	// First 10 requests should be allowed
	for i := 0; i < 10; i++ {
		w := httptest.NewRecorder()
		c, _ := gin.CreateTestContext(w)
		c.Request = httptest.NewRequest(http.MethodGet, "/", nil)
		c.Request.RemoteAddr = "192.168.1.1:12345"

		limiter.Middleware()(c)

		if c.IsAborted() {
			t.Errorf("request %d should not be aborted", i+1)
		}
	}

	// 11th request should be rate limited
	w := httptest.NewRecorder()
	c, _ := gin.CreateTestContext(w)
	c.Request = httptest.NewRequest(http.MethodGet, "/", nil)
	c.Request.RemoteAddr = "192.168.1.1:12345"

	limiter.Middleware()(c)

	if !c.IsAborted() {
		t.Error("11th request should be rate limited")
	}

	if w.Code != http.StatusTooManyRequests {
		t.Errorf("expected status %d, got %d", http.StatusTooManyRequests, w.Code)
	}
}

func TestRateLimiter_DifferentIPs(t *testing.T) {
	gin.SetMode(gin.TestMode)
	limiter := NewRateLimiter(5)

	// First IP
	for i := 0; i < 5; i++ {
		w := httptest.NewRecorder()
		c, _ := gin.CreateTestContext(w)
		c.Request = httptest.NewRequest(http.MethodGet, "/", nil)
		c.Request.RemoteAddr = "192.168.1.1:12345"

		limiter.Middleware()(c)

		if c.IsAborted() {
			t.Errorf("IP1 request %d should not be aborted", i+1)
		}
	}

	// Second IP should have its own limit
	for i := 0; i < 5; i++ {
		w := httptest.NewRecorder()
		c, _ := gin.CreateTestContext(w)
		c.Request = httptest.NewRequest(http.MethodGet, "/", nil)
		c.Request.RemoteAddr = "192.168.1.2:12345"

		limiter.Middleware()(c)

		if c.IsAborted() {
			t.Errorf("IP2 request %d should not be aborted", i+1)
		}
	}
}

func TestRateLimiter_Cleanup(t *testing.T) {
	limiter := NewRateLimiter(10)

	// Add some limiters
	limiter.getLimiter("192.168.1.1")
	limiter.getLimiter("192.168.1.2")

	if len(limiter.limiters) != 2 {
		t.Errorf("expected 2 limiters, got %d", len(limiter.limiters))
	}

	// Cleanup
	limiter.Cleanup(time.Minute)

	if len(limiter.limiters) != 0 {
		t.Errorf("expected 0 limiters after cleanup, got %d", len(limiter.limiters))
	}
}
