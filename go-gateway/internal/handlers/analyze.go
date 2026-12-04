package handlers

import (
	"context"
	"net/http"
	"time"

	"github.com/Seyyed-Hadi-Moeini/go-python-ai-gateway/internal/usecases"
	"github.com/gin-gonic/gin"
)

// AnalyzeHandler handles analysis requests
type AnalyzeHandler struct {
	analyzeUseCase *usecases.AnalyzeUseCase
}

// NewAnalyzeHandler creates a new AnalyzeHandler
func NewAnalyzeHandler(analyzeUseCase *usecases.AnalyzeUseCase) *AnalyzeHandler {
	return &AnalyzeHandler{
		analyzeUseCase: analyzeUseCase,
	}
}

// Handle processes analysis requests
func (h *AnalyzeHandler) Handle(c *gin.Context) {
	var req usecases.AnalyzeRequest
	if err := c.ShouldBindJSON(&req); err != nil {
		c.JSON(http.StatusBadRequest, gin.H{
			"error":   "invalid request",
			"message": err.Error(),
		})
		return
	}

	// Create context with timeout
	ctx, cancel := context.WithTimeout(c.Request.Context(), 5*time.Second)
	defer cancel()

	result, err := h.analyzeUseCase.Execute(ctx, &req)
	if err != nil {
		// Check for context deadline exceeded
		if ctx.Err() == context.DeadlineExceeded {
			c.JSON(http.StatusGatewayTimeout, gin.H{
				"error":   "timeout",
				"message": "request to Python service timed out",
			})
			return
		}

		// Check for context canceled
		if ctx.Err() == context.Canceled {
			c.JSON(http.StatusGatewayTimeout, gin.H{
				"error":   "canceled",
				"message": "request was canceled",
			})
			return
		}

		// Check if it's a service unavailable error
		if isServiceUnavailable(err) {
			c.JSON(http.StatusBadGateway, gin.H{
				"error":   "service unavailable",
				"message": "Python AI service is unavailable",
			})
			return
		}

		c.JSON(http.StatusInternalServerError, gin.H{
			"error":   "internal error",
			"message": err.Error(),
		})
		return
	}

	c.JSON(http.StatusOK, result)
}

func isServiceUnavailable(err error) bool {
	// Check if error indicates service is down
	errStr := err.Error()
	return contains(errStr, "connection refused") ||
		contains(errStr, "no such host") ||
		contains(errStr, "service unavailable")
}

func contains(s, substr string) bool {
	return len(s) >= len(substr) && (s == substr || len(s) > len(substr) && (s[:len(substr)] == substr || s[len(s)-len(substr):] == substr || containsSubstring(s, substr)))
}

func containsSubstring(s, substr string) bool {
	for i := 0; i <= len(s)-len(substr); i++ {
		if s[i:i+len(substr)] == substr {
			return true
		}
	}
	return false
}
