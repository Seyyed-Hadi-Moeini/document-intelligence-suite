# =============================================================================
# Go Python AI Gateway - Makefile
# =============================================================================

.PHONY: all build run test clean docker docker-compose lint vet

# Default target
all: build

# Build the binary
build:
	@echo "Building go-python-ai-gateway..."
	go build -o bin/server ./cmd/server

# Run the server
run:
	@echo "Starting server..."
	go run ./cmd/server

# Run tests
test:
	@echo "Running tests..."
	go test -v -race -coverprofile=coverage.out ./...
	go tool cover -html=coverage.out -o coverage.html

# Run tests with short output
test-short:
	@echo "Running tests (short)..."
	go test ./...

# Clean build artifacts
clean:
	@echo "Cleaning..."
	rm -rf bin/
	rm -f coverage.out coverage.html

# Build Docker image
docker:
	@echo "Building Docker image..."
	docker build -t go-python-ai-gateway:latest .

# Run with Docker Compose
docker-compose:
	@echo "Starting services with Docker Compose..."
	docker-compose up -d

# Stop Docker Compose
docker-down:
	@echo "Stopping services..."
	docker-compose down

# Run go vet
vet:
	@echo "Running go vet..."
	go vet ./...

# Run gofmt check
fmt:
	@echo "Checking formatting..."
	@if [ -n "$$(gofmt -l .)" ]; then \
		echo "The following files need formatting:"; \
		gofmt -l .; \
		exit 1; \
	fi
	@echo "All files are properly formatted."

# Format code
fmt-fix:
	@echo "Formatting code..."
	gofmt -w .

# Download dependencies
deps:
	@echo "Downloading dependencies..."
	go mod download
	go mod tidy

# Run linter (golangci-lint)
lint:
	@echo "Running linter..."
	golangci-lint run ./...

# Generate documentation
docs:
	@echo "Generating documentation..."
	godoc -http=:6060

# Show help
help:
	@echo "Available targets:"
	@echo "  build         - Build the binary"
	@echo "  run           - Run the server"
	@echo "  test          - Run tests with coverage"
	@echo "  test-short    - Run tests (short output)"
	@echo "  clean         - Clean build artifacts"
	@echo "  docker        - Build Docker image"
	@echo "  docker-compose - Start with Docker Compose"
	@echo "  docker-down   - Stop Docker Compose"
	@echo "  vet           - Run go vet"
	@echo "  fmt           - Check formatting"
	@echo "  fmt-fix       - Format code"
	@echo "  deps          - Download dependencies"
	@echo "  lint          - Run golangci-lint"
	@echo "  help          - Show this help"
