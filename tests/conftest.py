"""Pytest configuration and fixtures."""

import tempfile
import os
from pathlib import Path
import pytest


@pytest.fixture
def temp_repo():
    """Create a temporary directory for testing."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield tmpdir


@pytest.fixture
def sample_go_file():
    """Return sample Go file content."""
    return """package main

import (
    "fmt"
    "net/http"
)

// Engine is the main struct
type Engine struct {
    Router map[string]http.HandlerFunc
}

// NewEngine creates a new Engine
func NewEngine() *Engine {
    return &Engine{
        Router: make(map[string]http.HandlerFunc),
    }
}

// Run starts the server
func (e *Engine) Run(addr string) error {
    fmt.Println("Server starting on", addr)
    return http.ListenAndServe(addr, nil)
}
"""


@pytest.fixture
def sample_test_file():
    """Return sample Go test file content."""
    return """package main

import (
    "testing"
)

func TestNewEngine(t *testing.T) {
    e := NewEngine()
    if e == nil {
        t.Fatal("Expected non-nil Engine")
    }
}

func TestRun(t *testing.T) {
    e := NewEngine()
    // Note: Don't actually run the server in tests
    if e.Router == nil {
        t.Fatal("Expected Router to be initialized")
    }
}
"""
