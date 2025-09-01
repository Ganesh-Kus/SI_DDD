"""Unit tests for NautilusTrader configuration system."""

import pytest
from datetime import datetime, time
import pytz
from unittest.mock import patch, MagicMock

from traderx.engines.config.nautilus_config import (
    IndianMarketConfig,
    TraderXNautilusConfig
)


class TestIndianMarketConfig:
    """Test Indian market configuration."""

    def test_market_timezone(self):
        """Test that market timezone is set correctly."""
        assert IndianMarketConfig.MARKET_TIMEZONE == pytz.timezone("Asia/Kolkata")

    def test_market_hours(self):
        """Test market hours configuration."""
        assert IndianMarketConfig.MARKET_OPEN == "09:15"
        assert IndianMarketConfig.MARKET_CLOSE == "15:30"
        assert IndianMarketConfig.SQUARE_OFF_TIME == "15:15"

    def test_trading_sessions(self):
        """Test trading sessions configuration."""
        sessions = IndianMarketConfig.get_trading_sessions()

        assert "regular" in sessions
        assert "pre_market" in sessions
        assert "post_market" in sessions

        regular = sessions["regular"]
        assert regular["start"] == "09:15"
        assert regular["end"] == "15:30"
        assert regular["timezone"] == "Asia/Kolkata"

    def test_is_market_open_during_trading_hours(self):
        """Test market open check during trading hours."""
        # Create a time during trading hours
        trading_time = datetime(2024, 1, 15, 14, 30, 0)  # 2:30 PM IST
        trading_time = IndianMarketConfig.MARKET_TIMEZONE.localize(trading_time)

        assert IndianMarketConfig.is_market_open(trading_time)

    def test_is_market_open_before_open(self):
        """Test market open check before market opens."""
        early_time = datetime(2024, 1, 15, 8, 0, 0)  # 8:00 AM IST
        early_time = IndianMarketConfig.MARKET_TIMEZONE.localize(early_time)

        assert not IndianMarketConfig.is_market_open(early_time)

    def test_is_market_open_after_square_off(self):
        """Test market open check after square-off time."""
        late_time = datetime(2024, 1, 15, 15, 20, 0)  # 3:20 PM IST (after 3:15)
        late_time = IndianMarketConfig.MARKET_TIMEZONE.localize(late_time)

        assert not IndianMarketConfig.is_market_open(late_time)

    def test_get_next_market_open_same_day(self):
        """Test next market open calculation for same day."""
        morning_time = datetime(2024, 1, 15, 8, 0, 0)  # 8:00 AM IST
        morning_time = IndianMarketConfig.MARKET_TIMEZONE.localize(morning_time)

        next_open = IndianMarketConfig.get_next_market_open(morning_time)

        expected_open = datetime(2024, 1, 15, 9, 15, 0)
        expected_open = IndianMarketConfig.MARKET_TIMEZONE.localize(expected_open)

        assert next_open == expected_open

    def test_get_next_market_open_next_day(self):
        """Test next market open calculation for next day."""
        afternoon_time = datetime(2024, 1, 15, 16, 0, 0)  # 4:00 PM IST
        afternoon_time = IndianMarketConfig.MARKET_TIMEZONE.localize(afternoon_time)

        next_open = IndianMarketConfig.get_next_market_open(afternoon_time)

        # Should be next trading day (16th)
        expected_open = datetime(2024, 1, 16, 9, 15, 0)
        expected_open = IndianMarketConfig.MARKET_TIMEZONE.localize(expected_open)

        assert next_open == expected_open

    def test_get_next_market_open_skips_weekend(self):
        """Test next market open calculation skips weekends."""
        friday_afternoon = datetime(2024, 1, 12, 16, 0, 0)  # Friday 4:00 PM IST
        friday_afternoon = IndianMarketConfig.MARKET_TIMEZONE.localize(friday_afternoon)

        next_open = IndianMarketConfig.get_next_market_open(friday_afternoon)

        # Should be Monday (15th)
        expected_open = datetime(2024, 1, 15, 9, 15, 0)
        expected_open = IndianMarketConfig.MARKET_TIMEZONE.localize(expected_open)

        assert next_open == expected_open


class TestTraderXNautilusConfig:
    """Test TraderX Nautilus configuration factory."""

    @patch.dict('os.environ', {
        'DHAN_CLIENT_ID': 'test_client_id',
        'DHAN_ACCESS_TOKEN': 'test_token',
        'DHAN_SANDBOX': 'true'
    })
    def test_create_live_config_with_sandbox(self):
        """Test live config creation with sandbox credentials."""
        try:
            config = TraderXNautilusConfig.create_live_config(
                trader_id="TEST-001",
                log_level="DEBUG"
            )

            # Check that config was created
            assert config is not None
            assert hasattr(config, 'trader_id')

        except ImportError:
            # NautilusTrader not installed, skip test
            pytest.skip("NautilusTrader not available")

    @patch.dict('os.environ', {
        'DHAN_CLIENT_ID': '',
        'DHAN_ACCESS_TOKEN': '',
        'DHAN_SANDBOX': 'false'
    })
    def test_create_live_config_missing_credentials(self):
        """Test live config creation with missing credentials."""
        try:
            config = TraderXNautilusConfig.create_live_config()

            # Should still create config but with empty credentials
            assert config is not None

        except ImportError:
            pytest.skip("NautilusTrader not available")

    def test_create_backtest_config(self):
        """Test backtest config creation."""
        try:
            config = TraderXNautilusConfig.create_backtest_config(
                start_time="2024-01-15T09:15:00",
                end_time="2024-01-15T15:30:00",
                initial_balance=2000000.0
            )

            assert config is not None
            assert hasattr(config, 'engine')
            assert hasattr(config, 'venues')

        except ImportError:
            pytest.skip("NautilusTrader not available")

    def test_create_replay_config(self):
        """Test replay config creation."""
        config = TraderXNautilusConfig.create_replay_config(
            replay_date="2024-01-15",
            initial_balance=1500000.0
        )

        assert config["mode"] == "replay"
        assert config["replay_date"] == "2024-01-15"
        assert config["initial_balance"] == 1500000.0
        assert "market_config" in config
        assert "intrabar_simulation" in config
        assert "data_source" in config

    def test_replay_config_intrabar_simulation(self):
        """Test replay config intrabar simulation settings."""
        config = TraderXNautilusConfig.create_replay_config("2024-01-15")

        intrabar = config["intrabar_simulation"]
        assert intrabar["tick_interval_seconds"] == 1
        assert intrabar["volume_distribution"] == "realistic"
        assert intrabar["price_microstructure"] is True

    @patch.dict('os.environ', {
        'DUCKDB_PATH': '/custom/path/bars.duckdb',
        'PARQUET_ROOT': '/custom/parquet/path'
    })
    def test_replay_config_data_source(self):
        """Test replay config data source settings."""
        config = TraderXNautilusConfig.create_replay_config("2024-01-15")

        data_source = config["data_source"]
        assert data_source["type"] == "duckdb"
        assert data_source["path"] == "/custom/path/bars.duckdb"
        assert data_source["parquet_root"] == "/custom/parquet/path"

    def test_validate_configuration_valid(self):
        """Test configuration validation with valid config."""
        config = {
            "initial_balance": 1000000.0,
            "max_orders_per_second": 5
        }

        assert TraderXNautilusConfig.validate_configuration(config)

    def test_validate_configuration_invalid_balance(self):
        """Test configuration validation with invalid balance."""
        config = {
            "initial_balance": -1000.0
        }

        assert not TraderXNautilusConfig.validate_configuration(config)

    def test_validate_configuration_invalid_orders_per_second(self):
        """Test configuration validation with too many orders per second."""
        config = {
            "max_orders_per_second": 20  # Exceeds DHAN_MAX_ORDERS_PER_SECOND
        }

        assert not TraderXNautilusConfig.validate_configuration(config)

    def test_get_indian_market_instruments(self):
        """Test Indian market instruments configuration."""
        instruments = TraderXNautilusConfig.get_indian_market_instruments()

        assert "NSE_EQ" in instruments
        assert "NSE_FNO" in instruments

        nse_eq = instruments["NSE_EQ"]
        assert nse_eq["venue"] == "NSE"
        assert nse_eq["security_type"] == "EQUITY"
        assert nse_eq["price_precision"] == 2
        assert nse_eq["tick_size"] == 0.01

        nse_fno = instruments["NSE_FNO"]
        assert nse_fno["venue"] == "NFO"
        assert nse_fno["security_type"] == "FUTURES"
        assert nse_fno["lot_size"] == 50
