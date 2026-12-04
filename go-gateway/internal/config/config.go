package config

import (
	"fmt"
	"os"
	"strconv"
	"time"

	"github.com/gin-gonic/gin"
)

// Config holds all application configuration
type Config struct {
	Port              string
	PythonServiceURL  string
	RateLimitRPM      int
	RequestTimeout    time.Duration
	RetryMax          int
	RetryInitialDelay time.Duration
	Environment       string
}

// Load reads configuration from environment variables
func Load() (*Config, error) {
	cfg := &Config{
		Port:              getEnv("PORT", "8080"),
		PythonServiceURL:  getEnv("PYTHON_SERVICE_URL", "http://localhost:8000"),
		RateLimitRPM:      getEnvInt("RATE_LIMIT_RPM", 10),
		RequestTimeout:    getEnvDuration("REQUEST_TIMEOUT", 5*time.Second),
		RetryMax:          getEnvInt("RETRY_MAX", 3),
		RetryInitialDelay: getEnvDuration("RETRY_INITIAL_DELAY", 100*time.Millisecond),
		Environment:       getEnv("ENVIRONMENT", gin.ModeRelease),
	}

	if cfg.PythonServiceURL == "" {
		return nil, fmt.Errorf("PYTHON_SERVICE_URL is required")
	}

	if cfg.RateLimitRPM <= 0 {
		return nil, fmt.Errorf("RATE_LIMIT_RPM must be positive")
	}

	return cfg, nil
}

// getEnv returns environment variable value or default
func getEnv(key, defaultValue string) string {
	if value := os.Getenv(key); value != "" {
		return value
	}
	return defaultValue
}

// getEnvInt returns integer environment variable or default
func getEnvInt(key string, defaultValue int) int {
	if value := os.Getenv(key); value != "" {
		if intValue, err := strconv.Atoi(value); err == nil {
			return intValue
		}
	}
	return defaultValue
}

// getEnvDuration returns duration environment variable or default
func getEnvDuration(key string, defaultValue time.Duration) time.Duration {
	if value := os.Getenv(key); value != "" {
		if duration, err := time.ParseDuration(value); err == nil {
			return duration
		}
	}
	return defaultValue
}
