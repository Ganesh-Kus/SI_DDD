#!/usr/bin/env python3
"""
Test runner script for TraderX API testing framework.

This script provides a convenient way to run different types of tests
with appropriate configurations and reporting.
"""

import os
import sys
import argparse
import subprocess
from pathlib import Path
from typing import List, Optional


def run_command(cmd: List[str], cwd: Optional[Path] = None) -> int:
    """Run a command and return the exit code."""
    print(f"🚀 Running: {' '.join(cmd)}")
    if cwd:
        print(f"📁 Working directory: {cwd}")
    
    try:
        result = subprocess.run(cmd, cwd=cwd, check=False)
        return result.returncode
    except KeyboardInterrupt:
        print("\n❌ Test run interrupted by user")
        return 130
    except Exception as e:
        print(f"❌ Error running command: {e}")
        return 1


def setup_environment():
    """Set up test environment."""
    # Add project root to Python path
    project_root = Path(__file__).parent.parent.parent
    sys.path.insert(0, str(project_root))
    
    # Set environment variables
    os.environ["TESTING"] = "true"
    os.environ["PYTHONPATH"] = str(project_root)
    
    print("✅ Test environment configured")


def run_unit_tests(verbose: bool = False, coverage: bool = True) -> int:
    """Run unit tests."""
    print("🧪 Running unit tests...")
    
    cmd = ["python", "-m", "pytest", "api/tests/unit/"]
    
    if verbose:
        cmd.append("-v")
    
    if coverage:
        cmd.extend([
            "--cov=api",
            "--cov-report=term-missing",
            "--cov-report=html:api/tests/coverage_html"
        ])
    
    cmd.extend(["-m", "unit"])
    
    return run_command(cmd)


def run_integration_tests(verbose: bool = False) -> int:
    """Run integration tests."""
    print("🔗 Running integration tests...")
    
    cmd = ["python", "-m", "pytest", "api/tests/integration/"]
    
    if verbose:
        cmd.append("-v")
    
    cmd.extend(["-m", "integration"])
    
    return run_command(cmd)


def run_e2e_tests(verbose: bool = False) -> int:
    """Run end-to-end tests."""
    print("🌐 Running end-to-end tests...")
    
    cmd = ["python", "-m", "pytest", "api/tests/e2e/"]
    
    if verbose:
        cmd.append("-v")
    
    cmd.extend(["-m", "e2e"])
    
    return run_command(cmd)


def run_performance_tests(verbose: bool = False) -> int:
    """Run performance tests."""
    print("⚡ Running performance tests...")
    
    cmd = ["python", "-m", "pytest", "api/tests/performance/"]
    
    if verbose:
        cmd.append("-v")
    
    cmd.extend(["-m", "performance"])
    
    return run_command(cmd)


def run_all_tests(verbose: bool = False, coverage: bool = True, parallel: bool = False) -> int:
    """Run all tests."""
    print("🚀 Running all tests...")
    
    cmd = ["python", "-m", "pytest", "api/tests/"]
    
    if verbose:
        cmd.append("-v")
    
    if coverage:
        cmd.extend([
            "--cov=api",
            "--cov-report=term-missing",
            "--cov-report=html:api/tests/coverage_html",
            "--cov-report=xml:api/tests/coverage.xml"
        ])
    
    if parallel:
        cmd.extend(["-n", "auto"])  # Use pytest-xdist for parallel execution
    
    # Exclude slow tests by default
    cmd.extend(["-m", "not slow"])
    
    return run_command(cmd)


def run_slow_tests(verbose: bool = False) -> int:
    """Run slow tests."""
    print("🐌 Running slow tests...")
    
    cmd = ["python", "-m", "pytest", "api/tests/"]
    
    if verbose:
        cmd.append("-v")
    
    cmd.extend(["-m", "slow"])
    
    return run_command(cmd)


def run_specific_test(test_path: str, verbose: bool = False) -> int:
    """Run a specific test file or test function."""
    print(f"🎯 Running specific test: {test_path}")
    
    cmd = ["python", "-m", "pytest", test_path]
    
    if verbose:
        cmd.append("-v")
    
    return run_command(cmd)


def generate_coverage_report() -> int:
    """Generate coverage report."""
    print("📊 Generating coverage report...")
    
    cmd = ["python", "-m", "pytest", "api/tests/", "--cov=api", "--cov-report=html:api/tests/coverage_html"]
    
    return run_command(cmd)


def lint_code() -> int:
    """Run code linting."""
    print("🔍 Running code linting...")
    
    # Run flake8
    flake8_cmd = ["flake8", "api/"]
    flake8_result = run_command(flake8_cmd)
    
    # Run black check
    black_cmd = ["black", "--check", "api/"]
    black_result = run_command(black_cmd)
    
    # Run isort check
    isort_cmd = ["isort", "--check-only", "api/"]
    isort_result = run_command(isort_cmd)
    
    return max(flake8_result, black_result, isort_result)


def format_code() -> int:
    """Format code."""
    print("✨ Formatting code...")
    
    # Run black
    black_cmd = ["black", "api/"]
    black_result = run_command(black_cmd)
    
    # Run isort
    isort_cmd = ["isort", "api/"]
    isort_result = run_command(isort_cmd)
    
    return max(black_result, isort_result)


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description="TraderX API Test Runner")
    
    parser.add_argument(
        "test_type",
        choices=["unit", "integration", "e2e", "performance", "all", "slow", "coverage", "lint", "format"],
        nargs="?",
        default="all",
        help="Type of tests to run"
    )
    
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Verbose output"
    )
    
    parser.add_argument(
        "--no-coverage",
        action="store_true",
        help="Disable coverage reporting"
    )
    
    parser.add_argument(
        "-p", "--parallel",
        action="store_true",
        help="Run tests in parallel"
    )
    
    parser.add_argument(
        "-t", "--test",
        type=str,
        help="Run specific test file or function"
    )
    
    parser.add_argument(
        "--setup-only",
        action="store_true",
        help="Only set up environment, don't run tests"
    )
    
    args = parser.parse_args()
    
    # Set up environment
    setup_environment()
    
    if args.setup_only:
        print("✅ Environment setup complete")
        return 0
    
    # Run specific test if provided
    if args.test:
        return run_specific_test(args.test, args.verbose)
    
    # Run tests based on type
    coverage = not args.no_coverage
    
    if args.test_type == "unit":
        return run_unit_tests(args.verbose, coverage)
    elif args.test_type == "integration":
        return run_integration_tests(args.verbose)
    elif args.test_type == "e2e":
        return run_e2e_tests(args.verbose)
    elif args.test_type == "performance":
        return run_performance_tests(args.verbose)
    elif args.test_type == "all":
        return run_all_tests(args.verbose, coverage, args.parallel)
    elif args.test_type == "slow":
        return run_slow_tests(args.verbose)
    elif args.test_type == "coverage":
        return generate_coverage_report()
    elif args.test_type == "lint":
        return lint_code()
    elif args.test_type == "format":
        return format_code()
    else:
        print(f"❌ Unknown test type: {args.test_type}")
        return 1


if __name__ == "__main__":
    exit_code = main()
    
    if exit_code == 0:
        print("✅ All tests completed successfully!")
    else:
        print(f"❌ Tests failed with exit code: {exit_code}")
    
    sys.exit(exit_code)
