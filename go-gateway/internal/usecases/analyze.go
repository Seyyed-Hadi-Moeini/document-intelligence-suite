package usecases

import (
	"context"
	"fmt"

	"github.com/Seyyed-Hadi-Moeini/go-python-ai-gateway/internal/client"
)

// AnalyzeUseCase handles the analysis business logic
type AnalyzeUseCase struct {
	pythonClient *client.PythonClient
}

// NewAnalyzeUseCase creates a new AnalyzeUseCase
func NewAnalyzeUseCase(pythonClient *client.PythonClient) *AnalyzeUseCase {
	return &AnalyzeUseCase{
		pythonClient: pythonClient,
	}
}

// AnalyzeRequest represents the incoming analysis request
type AnalyzeRequest struct {
	Content string                 `json:"content" binding:"required,min=1"`
	Options map[string]interface{} `json:"options,omitempty"`
}

// AnalyzeResponse represents the analysis response
type AnalyzeResponse struct {
	Status string                 `json:"status"`
	Result map[string]interface{} `json:"result"`
}

// Execute performs the analysis
func (u *AnalyzeUseCase) Execute(ctx context.Context, req *AnalyzeRequest) (*AnalyzeResponse, error) {
	if req.Content == "" {
		return nil, fmt.Errorf("content is required")
	}

	pythonReq := &client.AnalyzeRequest{
		Content: req.Content,
		Options: req.Options,
	}

	pythonResp, err := u.pythonClient.Analyze(ctx, pythonReq)
	if err != nil {
		return nil, fmt.Errorf("analysis failed: %w", err)
	}

	return &AnalyzeResponse{
		Status: pythonResp.Status,
		Result: pythonResp.Result,
	}, nil
}
