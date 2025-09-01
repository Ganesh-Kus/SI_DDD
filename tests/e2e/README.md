# End-to-End (E2E) Tests

This directory contains comprehensive end-to-end tests for the TraderX trading system. These tests validate complete workflows from data ingestion through strategy execution to order placement and portfolio management.

## Test Categories

### 1. Complete Trading Workflows (`test_complete_trading_workflow.py`)
- **Backtesting Workflows**: Complete EMA ATR strategy backtests with real data
- **Live Trading Simulation**: Simulated live trading with paper broker
- **Replay Trading**: Historical data replay at various speeds
- **Multi-Symbol Trading**: Portfolio-level trading across multiple instruments
- **Risk Management**: Validation of risk constraints and position sizing

### 2. Dashboard Integration (`test_dashboard_integration.py`)
- **Backtesting Page**: End-to-end backtesting functionality
- **Live Trading Page**: Real-time trading simulation
- **Replay Trading Page**: Historical replay functionality
- **Scalping Page**: High-frequency trading scenarios
- **Data Pipeline**: Complete ETL to dashboard data flow

### 3. System Resilience (`test_system_resilience.py`)
- **Database Resilience**: Connection recovery, corruption handling
- **Broker Resilience**: Connection failures, order rejections
- **Strategy Resilience**: Exception handling, missing data scenarios
- **Stress Testing**: High-frequency trading, concurrent operations
- **Error Recovery**: Network interruptions, system overload

### 4. Performance Benchmarks (`test_performance_benchmarks.py`)
- **Data Access Performance**: Large dataset queries, concurrent access
- **Backtest Performance**: Single/multi-strategy execution speed
- **Live Trading Performance**: Tick processing, multi-symbol handling
- **Memory Performance**: Resource usage scaling, cleanup efficiency

## Test Data

### Comprehensive Market Data
- **Symbols**: RELIANCE, TCS, INFY, HDFCBANK, ICICIBANK, WIPRO, LT, BHARTIARTL
- **Duration**: 5 trading days (configurable)
- **Frequency**: 1-minute OHLCV data
- **Realism**: Proper market hours, volatility patterns, volume distributions
- **Size**: ~50,000+ data points for comprehensive testing

### Test Scenarios
- **Conservative**: Low-risk, longer-term parameters
- **Moderate**: Balanced risk-return parameters
- **Aggressive**: High-risk, short-term parameters
- **Scalping**: Ultra-short-term, high-frequency parameters

## Running E2E Tests

### Prerequisites
```bash
# Install test dependencies
pip install pytest pytest-asyncio pytest-cov psutil

# Ensure TraderX system is properly installed
pip install -e .
```

### Run All E2E Tests
```bash
# Run all E2E tests
pytest tests/e2e/ -v

# Run with coverage
pytest tests/e2e/ -v --cov=traderx --cov-report=html
```

### Run Specific Test Categories
```bash
# Run only trading workflow tests
pytest tests/e2e/test_complete_trading_workflow.py -v

# Run only performance benchmarks
pytest tests/e2e/test_performance_benchmarks.py -v

# Run only resilience tests
pytest tests/e2e/test_system_resilience.py -v

# Run only dashboard integration tests
pytest tests/e2e/test_dashboard_integration.py -v
```

### Run Tests by Markers
```bash
# Run performance tests only
pytest tests/e2e/ -m performance -v

# Run resilience tests only
pytest tests/e2e/ -m resilience -v

# Run slow tests only
pytest tests/e2e/ -m slow -v

# Skip slow tests
pytest tests/e2e/ -m "not slow" -v
```

### Parallel Execution
```bash
# Run tests in parallel (requires pytest-xdist)
pip install pytest-xdist
pytest tests/e2e/ -n auto -v
```

## Test Configuration

### Performance Thresholds
The tests include performance assertions with configurable thresholds:

- **Data Load Rate**: ≥1,000 records/second
- **Query Rate**: ≥5,000 records/second
- **Tick Processing**: ≥500 ticks/second
- **Backtest Rate**: ≥1,000 data points/second
- **Memory Limit**: ≤500 MB for standard tests
- **Query Timeout**: ≤5 seconds
- **Backtest Timeout**: ≤300 seconds

### Test Markers
- `@pytest.mark.e2e`: End-to-end test
- `@pytest.mark.performance`: Performance benchmark
- `@pytest.mark.resilience`: Resilience/stress test
- `@pytest.mark.slow`: Long-running test

## Test Structure

### Fixtures (`conftest.py`)
- **comprehensive_market_data**: Large, realistic market dataset
- **clean_market_adapter**: Fresh DuckDB adapter
- **clean_paper_broker**: Fresh paper broker
- **mock_dhan_broker**: Mocked Dhan broker for testing
- **strategy_configs**: Standard strategy configurations
- **test_scenarios**: Predefined test scenarios

### Custom Assertions
- `assert_performance_within_limits()`: Validate performance metrics
- `assert_backtest_result_valid()`: Validate backtest results
- `assert_system_resources_within_limits()`: Validate resource usage

## Expected Test Results

### Successful Test Run
```
tests/e2e/test_complete_trading_workflow.py::TestCompleteBacktestWorkflow::test_backtest_ema_atr_strategy_complete PASSED
tests/e2e/test_dashboard_integration.py::TestBacktestingPageIntegration::test_backtesting_page_workflow PASSED
tests/e2e/test_system_resilience.py::TestDatabaseResilience::test_database_connection_recovery PASSED
tests/e2e/test_performance_benchmarks.py::TestDataAccessPerformance::test_duckdb_large_dataset_performance PASSED

✅ All E2E tests passed successfully!
```

### Performance Metrics Output
```
✅ DuckDB Large Dataset Performance:
   Total records: 50,000
   Load time: 2.45s (20,408 records/sec)
   Single symbol query: 0.123s (8,130 records/sec)
   Memory used: 45.2 MB
   Peak memory: 67.8 MB
   Avg CPU: 15.3%
```

## Troubleshooting

### Common Issues

#### Memory Issues
```bash
# If tests fail due to memory constraints
export PYTEST_CURRENT_TEST_MEMORY_LIMIT=1000  # Increase limit to 1GB
pytest tests/e2e/ -v
```

#### Timeout Issues
```bash
# Increase timeout for slow systems
pytest tests/e2e/ --timeout=600 -v  # 10 minute timeout
```

#### Database Lock Issues
```bash
# Run tests sequentially if database locking occurs
pytest tests/e2e/ -v --maxfail=1
```

### Performance Tuning
If performance tests fail on slower systems:

1. **Adjust thresholds** in `conftest.py`:
   ```python
   'data_load_rate_min': 500,      # Reduce from 1000
   'query_rate_min': 2500,         # Reduce from 5000
   'tick_processing_min': 250,     # Reduce from 500
   ```

2. **Reduce test data size** in test fixtures:
   ```python
   test_data = performance_test_data['data'].head(10000)  # Use smaller dataset
   ```

3. **Skip performance tests**:
   ```bash
   pytest tests/e2e/ -m "not performance" -v
   ```

## Integration with CI/CD

### GitHub Actions Example
```yaml
name: E2E Tests
on: [push, pull_request]

jobs:
  e2e-tests:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - name: Set up Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.11'
      
      - name: Install dependencies
        run: |
          pip install -e .
          pip install pytest pytest-asyncio pytest-cov psutil
      
      - name: Run E2E tests
        run: |
          pytest tests/e2e/ -v --cov=traderx --cov-report=xml
      
      - name: Upload coverage
        uses: codecov/codecov-action@v3
        with:
          file: ./coverage.xml
```

## Monitoring and Metrics

The E2E tests provide comprehensive metrics for system monitoring:

### Performance Metrics
- Execution times for all major operations
- Throughput rates (records/second, ticks/second)
- Memory usage patterns
- CPU utilization

### Business Metrics
- Trading strategy performance
- Risk management effectiveness
- Order execution accuracy
- Portfolio management correctness

### System Health Metrics
- Database connection stability
- Error recovery effectiveness
- Resource cleanup efficiency
- Concurrent operation handling

## Contributing

When adding new E2E tests:

1. **Follow naming conventions**: `test_<category>_<specific_test>.py`
2. **Use appropriate markers**: Add `@pytest.mark.e2e` and specific markers
3. **Include performance assertions**: Validate system performance
4. **Add comprehensive documentation**: Explain test purpose and expected results
5. **Use shared fixtures**: Leverage existing test data and configurations
6. **Validate real scenarios**: Ensure tests reflect actual usage patterns

## Best Practices

1. **Test Real Workflows**: E2E tests should validate complete user journeys
2. **Use Realistic Data**: Test with data that matches production characteristics
3. **Validate Performance**: Include performance assertions for critical paths
4. **Test Error Scenarios**: Validate system behavior under failure conditions
5. **Monitor Resources**: Track memory and CPU usage during tests
6. **Cleanup Resources**: Ensure proper cleanup to prevent test interference
7. **Document Results**: Provide clear output showing test results and metrics
