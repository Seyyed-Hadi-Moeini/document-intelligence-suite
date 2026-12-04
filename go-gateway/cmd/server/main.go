package main

import (
	"context"
	"fmt"
	"log/slog"
	"net/http"
	"os"
	"os/signal"
	"syscall"
	"time"

	"github.com/Seyyed-Hadi-Moeini/go-python-ai-gateway/internal/client"
	"github.com/Seyyed-Hadi-Moeini/go-python-ai-gateway/internal/config"
	"github.com/Seyyed-Hadi-Moeini/go-python-ai-gateway/internal/handlers"
	"github.com/Seyyed-Hadi-Moeini/go-python-ai-gateway/internal/middleware"
	"github.com/Seyyed-Hadi-Moeini/go-python-ai-gateway/internal/usecases"
	"github.com/gin-gonic/gin"
)

// HealthResponse represents health check response
type HealthResponse struct {
	Status    string `json:"status"`
	Timestamp string `json:"timestamp"`
	Version   string `json:"version"`
}

// ReadyResponse represents readiness check response
type ReadyResponse struct {
	Status    string `json:"status"`
	Timestamp string `json:"timestamp"`
	Checks    map[string]string `json:"checks"`
}

var (
	version   = "1.0.0"
	startTime time.Time
)

func main() {
	startTime = time.Now()

	// Load configuration
	cfg, err := config.Load()
	if err != nil {
		slog.Error("Failed to load configuration", "error", err)
		os.Exit(1)
	}

	// Set Gin mode
	if cfg.Environment != "" {
		gin.SetMode(cfg.Environment)
	}

	// Create dependencies
	pythonClient := client.NewPythonClient(
		cfg.PythonServiceURL,
		cfg.RequestTimeout,
		cfg.RetryMax,
		cfg.RetryInitialDelay,
	)
	analyzeUseCase := usecases.NewAnalyzeUseCase(pythonClient)
	analyzeHandler := handlers.NewAnalyzeHandler(analyzeUseCase)
	rateLimiter := middleware.NewRateLimiter(cfg.RateLimitRPM)

	// Create router
	router := gin.New()

	// Global middleware
	router.Use(gin.Recovery())
	router.Use(loggingMiddleware())
	router.Use(corsMiddleware())

	// Rate limiter middleware for API routes
	apiLimiter := rateLimiter.Middleware()

	// Health check endpoints (no rate limiting)
	router.GET("/healthz", healthzHandler)
	router.GET("/readyz", readyzHandler)

	// API v1 group
	v1 := router.Group("/api/v1")
	v1.Use(apiLimiter)
	{
		v1.GET("/status", statusHandler)
		v1.POST("/analyze", analyzeHandler.Handle)
	}

	// Create HTTP server
	srv := &http.Server{
		Addr:         ":" + cfg.Port,
		Handler:      router,
		ReadTimeout:  10 * time.Second,
		WriteTimeout: 10 * time.Second,
		IdleTimeout:  60 * time.Second,
	}

	// Start server in goroutine
	go func() {
		slog.Info("Starting server",
			"port", cfg.Port,
			"environment", cfg.Environment,
			"python_service", cfg.PythonServiceURL,
		)
		if err := srv.ListenAndServe(); err != nil && err != http.ErrServerClosed {
			slog.Error("Server failed to start", "error", err)
			os.Exit(1)
		}
	}()

	// Graceful shutdown
	quit := make(chan os.Signal, 1)
	signal.Notify(quit, syscall.SIGINT, syscall.SIGTERM)
	<-quit

	slog.Info("Shutting down server gracefully")

	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()

	if err := srv.Shutdown(ctx); err != nil {
		slog.Error("Server forced to shutdown", "error", err)
		os.Exit(1)
	}

	slog.Info("Server exited cleanly")
}

// healthzHandler handles liveness probe
func healthzHandler(c *gin.Context) {
	c.JSON(http.StatusOK, HealthResponse{
		Status:    "healthy",
		Timestamp: time.Now().UTC().Format(time.RFC3339),
		Version:   version,
	})
}

// readyzHandler handles readiness probe
func readyzHandler(c *gin.Context) {
	checks := map[string]string{
		"server": "ready",
	}

	allReady := true
	for _, status := range checks {
		if status != "ready" {
			allReady = false
			break
		}
	}

	statusCode := http.StatusOK
	statusText := "ready"
	if !allReady {
		statusCode = http.StatusServiceUnavailable
		statusText = "not ready"
	}

	c.JSON(statusCode, ReadyResponse{
		Status:    statusText,
		Timestamp: time.Now().UTC().Format(time.RFC3339),
		Checks:    checks,
	})
}

// statusHandler returns server status
func statusHandler(c *gin.Context) {
	uptime := time.Since(startTime).String()
	c.JSON(http.StatusOK, gin.H{
		"status":  "running",
		"version": version,
		"uptime":  uptime,
	})
}

// loggingMiddleware logs all requests
func loggingMiddleware() gin.HandlerFunc {
	return func(c *gin.Context) {
		start := time.Now()
		path := c.Request.URL.Path
		method := c.Request.Method

		c.Next()

		latency := time.Since(start)
		statusCode := c.Writer.Status()

		slog.Info("HTTP request",
			"method", method,
			"path", path,
			"status", statusCode,
			"latency", latency.String(),
			"client_ip", c.ClientIP(),
			"user_agent", c.Request.UserAgent(),
		)
	}
}

// corsMiddleware handles CORS
func corsMiddleware() gin.HandlerFunc {
	return func(c *gin.Context) {
		c.Header("Access-Control-Allow-Origin", "*")
		c.Header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
		c.Header("Access-Control-Allow-Headers", "Content-Type, Authorization, X-Request-ID")

		if c.Request.Method == "OPTIONS" {
			c.AbortWithStatus(http.StatusNoContent)
			return
		}

		c.Next()
	}
}

// Ensure fmt is used
var _ = fmt.Sprintf
