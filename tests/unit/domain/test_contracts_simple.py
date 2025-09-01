"""
Simplified unit tests for domain contracts (ports/interfaces).

Tests the basic contract structure without detailed method signature validation.
"""

import pytest
from abc import ABC

from traderx.domain.contracts import (
    MarketDataPort, BrokerPort, EnginePort, RiskPort, MetricsPort
)


class TestContractsBasic:
    """Basic tests for contract structure."""
    
    def test_market_data_port_is_abstract(self):
        """Test that MarketDataPort is abstract."""
        with pytest.raises(TypeError):
            MarketDataPort()
    
    def test_broker_port_is_abstract(self):
        """Test that BrokerPort is abstract."""
        with pytest.raises(TypeError):
            BrokerPort()
    
    def test_engine_port_is_abstract(self):
        """Test that EnginePort is abstract."""
        with pytest.raises(TypeError):
            EnginePort()
    
    def test_risk_port_is_abstract(self):
        """Test that RiskPort is abstract."""
        with pytest.raises(TypeError):
            RiskPort()
    
    def test_metrics_port_is_abstract(self):
        """Test that MetricsPort is abstract."""
        with pytest.raises(TypeError):
            MetricsPort()
    
    def test_contracts_are_abc_subclasses(self):
        """Test that all contracts inherit from ABC."""
        contracts = [MarketDataPort, BrokerPort, EnginePort, RiskPort, MetricsPort]
        
        for contract in contracts:
            assert issubclass(contract, ABC)
    
    def test_contracts_have_abstract_methods(self):
        """Test that contracts have abstract methods."""
        # MarketDataPort should have abstract methods
        assert len(MarketDataPort.__abstractmethods__) > 0
        
        # BrokerPort should have abstract methods
        assert len(BrokerPort.__abstractmethods__) > 0
        
        # EnginePort should have abstract methods
        assert len(EnginePort.__abstractmethods__) > 0
    
    def test_contract_method_existence(self):
        """Test that key methods exist on contracts."""
        # MarketDataPort key methods
        assert hasattr(MarketDataPort, 'fetch_ohlcv')
        assert hasattr(MarketDataPort, 'get_ltp')
        
        # BrokerPort key methods
        assert hasattr(BrokerPort, 'place_order')
        assert hasattr(BrokerPort, 'get_positions')
        
        # EnginePort key methods
        assert hasattr(EnginePort, 'run_backtest')
        assert hasattr(EnginePort, 'run_live')
