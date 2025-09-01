"""
Unit tests for strategy factory pattern.

Tests the strategy factory implementation, strategy registration,
and dynamic strategy creation following factory pattern principles.
"""

import pytest
from datetime import datetime
from unittest.mock import MagicMock, patch
from typing import Dict, Any, Type
from abc import ABC, abstractmethod

from traderx.strategy.base.factory import (
    StrategyFactory, StrategyRegistry, StrategyConfig,
    register_strategy, create_strategy, get_available_strategies
)
from traderx.strategy.base.strategy import TraderXStrategy
from traderx.strategy.ema_atr.strategy import EMAATRStrategy
from traderx.strategy.ema_atr.config import EMAATRConfig
from traderx.domain.models.value_objects import Symbol, TimeFrame


# Mock strategy implementations for testing
class MockStrategy(TraderXStrategy):
    """Mock strategy for testing."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.symbol = Symbol(config.get('symbol', 'RELIANCE'))
        self.timeframe = TimeFrame(config.get('timeframe', '1T'))
        self.state = 'INITIALIZED'
    
    async def initialize(self):
        self.state = 'RUNNING'
    
    async def on_bar(self, bar_data):
        pass
    
    async def on_tick(self, tick_data):
        pass
    
    async def on_order_update(self, order_update):
        pass
    
    async def generate_signals(self):
        return []
    
    def get_state(self):
        return self.state


class AnotherMockStrategy(TraderXStrategy):
    """Another mock strategy for testing."""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.symbol = Symbol(config.get('symbol', 'TCS'))
        self.timeframe = TimeFrame(config.get('timeframe', '5T'))
        self.state = 'INITIALIZED'
    
    async def initialize(self):
        self.state = 'RUNNING'
    
    async def on_bar(self, bar_data):
        pass
    
    async def on_tick(self, tick_data):
        pass
    
    async def on_order_update(self, order_update):
        pass
    
    async def generate_signals(self):
        return [{'signal': 'BUY', 'confidence': 0.8}]
    
    def get_state(self):
        return self.state


class TestStrategyRegistry:
    """Test StrategyRegistry implementation."""
    
    @pytest.fixture
    def registry(self):
        """Create fresh strategy registry for testing."""
        return StrategyRegistry()
    
    def test_registry_initialization(self, registry):
        """Test registry initialization."""
        assert isinstance(registry.strategies, dict)
        assert len(registry.strategies) == 0
    
    def test_register_strategy(self, registry):
        """Test registering a strategy."""
        registry.register('mock_strategy', MockStrategy)
        
        assert 'mock_strategy' in registry.strategies
        assert registry.strategies['mock_strategy'] == MockStrategy
    
    def test_register_multiple_strategies(self, registry):
        """Test registering multiple strategies."""
        registry.register('mock_strategy', MockStrategy)
        registry.register('another_mock', AnotherMockStrategy)
        
        assert len(registry.strategies) == 2
        assert 'mock_strategy' in registry.strategies
        assert 'another_mock' in registry.strategies
    
    def test_register_duplicate_strategy(self, registry):
        """Test registering duplicate strategy name."""
        registry.register('mock_strategy', MockStrategy)
        
        # Should raise error for duplicate registration
        with pytest.raises(ValueError, match="Strategy 'mock_strategy' is already registered"):
            registry.register('mock_strategy', AnotherMockStrategy)
    
    def test_register_strategy_with_override(self, registry):
        """Test registering strategy with override flag."""
        registry.register('mock_strategy', MockStrategy)
        
        # Should allow override with flag
        registry.register('mock_strategy', AnotherMockStrategy, override=True)
        
        assert registry.strategies['mock_strategy'] == AnotherMockStrategy
    
    def test_get_strategy_class(self, registry):
        """Test getting strategy class."""
        registry.register('mock_strategy', MockStrategy)
        
        strategy_class = registry.get_strategy_class('mock_strategy')
        assert strategy_class == MockStrategy
    
    def test_get_nonexistent_strategy(self, registry):
        """Test getting non-existent strategy."""
        with pytest.raises(KeyError, match="Strategy 'nonexistent' not found"):
            registry.get_strategy_class('nonexistent')
    
    def test_list_strategies(self, registry):
        """Test listing registered strategies."""
        registry.register('mock_strategy', MockStrategy)
        registry.register('another_mock', AnotherMockStrategy)
        
        strategies = registry.list_strategies()
        
        assert isinstance(strategies, list)
        assert len(strategies) == 2
        assert 'mock_strategy' in strategies
        assert 'another_mock' in strategies
    
    def test_unregister_strategy(self, registry):
        """Test unregistering a strategy."""
        registry.register('mock_strategy', MockStrategy)
        assert 'mock_strategy' in registry.strategies
        
        registry.unregister('mock_strategy')
        assert 'mock_strategy' not in registry.strategies
    
    def test_unregister_nonexistent_strategy(self, registry):
        """Test unregistering non-existent strategy."""
        with pytest.raises(KeyError, match="Strategy 'nonexistent' not found"):
            registry.unregister('nonexistent')
    
    def test_clear_registry(self, registry):
        """Test clearing the registry."""
        registry.register('mock_strategy', MockStrategy)
        registry.register('another_mock', AnotherMockStrategy)
        
        assert len(registry.strategies) == 2
        
        registry.clear()
        assert len(registry.strategies) == 0
    
    def test_registry_contains(self, registry):
        """Test registry contains method."""
        registry.register('mock_strategy', MockStrategy)
        
        assert registry.contains('mock_strategy') is True
        assert registry.contains('nonexistent') is False
    
    def test_registry_iteration(self, registry):
        """Test registry iteration."""
        registry.register('mock_strategy', MockStrategy)
        registry.register('another_mock', AnotherMockStrategy)
        
        strategy_names = list(registry)
        
        assert len(strategy_names) == 2
        assert 'mock_strategy' in strategy_names
        assert 'another_mock' in strategy_names


class TestStrategyFactory:
    """Test StrategyFactory implementation."""
    
    @pytest.fixture
    def factory(self):
        """Create strategy factory for testing."""
        return StrategyFactory()
    
    @pytest.fixture
    def sample_config(self):
        """Sample strategy configuration."""
        return {
            'symbol': 'RELIANCE',
            'timeframe': '1T',
            'fast_ema_period': 9,
            'slow_ema_period': 21,
            'atr_period': 14,
            'risk_per_trade': 0.02
        }
    
    def test_factory_initialization(self, factory):
        """Test factory initialization."""
        assert isinstance(factory.registry, StrategyRegistry)
        assert factory.default_config is not None
    
    def test_register_strategy_via_factory(self, factory):
        """Test registering strategy via factory."""
        factory.register_strategy('mock_strategy', MockStrategy)
        
        assert factory.registry.contains('mock_strategy')
        assert factory.registry.get_strategy_class('mock_strategy') == MockStrategy
    
    def test_create_strategy_basic(self, factory, sample_config):
        """Test basic strategy creation."""
        factory.register_strategy('mock_strategy', MockStrategy)
        
        strategy = factory.create_strategy('mock_strategy', sample_config)
        
        assert isinstance(strategy, MockStrategy)
        assert strategy.config == sample_config
        assert strategy.symbol == Symbol('RELIANCE')
        assert strategy.timeframe == TimeFrame('1T')
    
    def test_create_strategy_with_defaults(self, factory):
        """Test creating strategy with default configuration."""
        factory.register_strategy('mock_strategy', MockStrategy)
        
        # Create with minimal config, should use defaults
        minimal_config = {'symbol': 'TCS'}
        strategy = factory.create_strategy('mock_strategy', minimal_config)
        
        assert isinstance(strategy, MockStrategy)
        assert strategy.symbol == Symbol('TCS')
        # Should have default timeframe
        assert strategy.timeframe == TimeFrame('1T')
    
    def test_create_nonexistent_strategy(self, factory, sample_config):
        """Test creating non-existent strategy."""
        with pytest.raises(KeyError, match="Strategy 'nonexistent' not found"):
            factory.create_strategy('nonexistent', sample_config)
    
    def test_create_strategy_with_validation(self, factory, sample_config):
        """Test creating strategy with configuration validation."""
        factory.register_strategy('mock_strategy', MockStrategy)
        
        # Invalid configuration
        invalid_config = {
            'symbol': '',  # Invalid empty symbol
            'timeframe': '1T'
        }
        
        with pytest.raises(ValueError, match="Invalid configuration"):
            factory.create_strategy('mock_strategy', invalid_config, validate=True)
    
    def test_create_multiple_strategies(self, factory, sample_config):
        """Test creating multiple strategy instances."""
        factory.register_strategy('mock_strategy', MockStrategy)
        
        strategy1 = factory.create_strategy('mock_strategy', sample_config)
        strategy2 = factory.create_strategy('mock_strategy', sample_config)
        
        # Should be different instances
        assert strategy1 is not strategy2
        assert isinstance(strategy1, MockStrategy)
        assert isinstance(strategy2, MockStrategy)
    
    def test_get_available_strategies(self, factory):
        """Test getting available strategies."""
        factory.register_strategy('mock_strategy', MockStrategy)
        factory.register_strategy('another_mock', AnotherMockStrategy)
        
        available = factory.get_available_strategies()
        
        assert isinstance(available, list)
        assert len(available) == 2
        assert 'mock_strategy' in available
        assert 'another_mock' in available
    
    def test_factory_with_metadata(self, factory):
        """Test factory with strategy metadata."""
        metadata = {
            'description': 'Mock strategy for testing',
            'author': 'Test Author',
            'version': '1.0.0',
            'parameters': ['symbol', 'timeframe']
        }
        
        factory.register_strategy('mock_strategy', MockStrategy, metadata=metadata)
        
        strategy_info = factory.get_strategy_info('mock_strategy')
        
        assert strategy_info['class'] == MockStrategy
        assert strategy_info['metadata'] == metadata
    
    def test_factory_strategy_categories(self, factory):
        """Test factory with strategy categories."""
        factory.register_strategy('trend_strategy', MockStrategy, category='trend')
        factory.register_strategy('mean_reversion', AnotherMockStrategy, category='mean_reversion')
        
        trend_strategies = factory.get_strategies_by_category('trend')
        mean_reversion_strategies = factory.get_strategies_by_category('mean_reversion')
        
        assert len(trend_strategies) == 1
        assert 'trend_strategy' in trend_strategies
        assert len(mean_reversion_strategies) == 1
        assert 'mean_reversion' in mean_reversion_strategies
    
    def test_factory_configuration_templates(self, factory):
        """Test factory with configuration templates."""
        template = {
            'symbol': '${SYMBOL}',
            'timeframe': '1T',
            'risk_per_trade': 0.02
        }
        
        factory.register_strategy('mock_strategy', MockStrategy, config_template=template)
        
        # Create strategy with template substitution
        config = factory.create_config_from_template('mock_strategy', {'SYMBOL': 'RELIANCE'})
        
        assert config['symbol'] == 'RELIANCE'
        assert config['timeframe'] == '1T'
        assert config['risk_per_trade'] == 0.02


class TestStrategyFactoryDecorator:
    """Test strategy factory decorator functionality."""
    
    def test_register_strategy_decorator(self):
        """Test @register_strategy decorator."""
        factory = StrategyFactory()
        
        @register_strategy('decorated_strategy', factory=factory)
        class DecoratedStrategy(TraderXStrategy):
            def __init__(self, config):
                self.config = config
            
            async def initialize(self): pass
            async def on_bar(self, bar_data): pass
            async def on_tick(self, tick_data): pass
            async def on_order_update(self, order_update): pass
            async def generate_signals(self): return []
            def get_state(self): return 'INITIALIZED'
        
        # Strategy should be automatically registered
        assert factory.registry.contains('decorated_strategy')
        assert factory.registry.get_strategy_class('decorated_strategy') == DecoratedStrategy
    
    def test_register_strategy_decorator_with_metadata(self):
        """Test @register_strategy decorator with metadata."""
        factory = StrategyFactory()
        
        @register_strategy('decorated_with_meta', factory=factory, 
                         metadata={'description': 'Decorated strategy'})
        class DecoratedWithMetaStrategy(TraderXStrategy):
            def __init__(self, config):
                self.config = config
            
            async def initialize(self): pass
            async def on_bar(self, bar_data): pass
            async def on_tick(self, tick_data): pass
            async def on_order_update(self, order_update): pass
            async def generate_signals(self): return []
            def get_state(self): return 'INITIALIZED'
        
        strategy_info = factory.get_strategy_info('decorated_with_meta')
        assert strategy_info['metadata']['description'] == 'Decorated strategy'


class TestStrategyFactoryIntegration:
    """Test strategy factory integration scenarios."""
    
    def test_factory_with_real_ema_atr_strategy(self):
        """Test factory with real EMA ATR strategy."""
        factory = StrategyFactory()
        factory.register_strategy('ema_atr', EMAATRStrategy)
        
        config = {
            'symbol': 'RELIANCE',
            'timeframe': '1T',
            'fast_ema_period': 9,
            'slow_ema_period': 21,
            'atr_period': 14,
            'risk_per_trade': 0.02,
            'max_daily_loss': 0.05
        }
        
        strategy = factory.create_strategy('ema_atr', config)
        
        assert isinstance(strategy, EMAATRStrategy)
        assert strategy.config.fast_ema_period == 9
        assert strategy.config.slow_ema_period == 21
    
    def test_factory_configuration_validation_integration(self):
        """Test factory with configuration validation integration."""
        factory = StrategyFactory()
        factory.register_strategy('ema_atr', EMAATRStrategy)
        
        # Invalid configuration - fast EMA > slow EMA
        invalid_config = {
            'symbol': 'RELIANCE',
            'timeframe': '1T',
            'fast_ema_period': 21,  # Invalid: greater than slow
            'slow_ema_period': 9,
            'atr_period': 14
        }
        
        with pytest.raises(ValueError):
            factory.create_strategy('ema_atr', invalid_config, validate=True)
    
    def test_factory_plugin_loading(self):
        """Test factory with plugin loading."""
        factory = StrategyFactory()
        
        # Mock plugin loading
        with patch('importlib.import_module') as mock_import:
            mock_module = MagicMock()
            mock_module.strategy_class = MockStrategy
            mock_module.strategy_name = 'plugin_strategy'
            mock_import.return_value = mock_module
            
            factory.load_plugin('mock_plugin_module')
            
            assert factory.registry.contains('plugin_strategy')
    
    def test_factory_configuration_from_file(self):
        """Test factory with configuration from file."""
        import tempfile
        import yaml
        
        factory = StrategyFactory()
        factory.register_strategy('mock_strategy', MockStrategy)
        
        config_data = {
            'symbol': 'RELIANCE',
            'timeframe': '1T',
            'parameters': {
                'fast_ema_period': 9,
                'slow_ema_period': 21
            }
        }
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            yaml.dump(config_data, f)
            config_file = f.name
        
        try:
            strategy = factory.create_strategy_from_file('mock_strategy', config_file)
            
            assert isinstance(strategy, MockStrategy)
            assert strategy.config['symbol'] == 'RELIANCE'
        
        finally:
            import os
            if os.path.exists(config_file):
                os.unlink(config_file)
    
    def test_factory_batch_creation(self):
        """Test factory batch strategy creation."""
        factory = StrategyFactory()
        factory.register_strategy('mock_strategy', MockStrategy)
        
        configs = [
            {'symbol': 'RELIANCE', 'timeframe': '1T'},
            {'symbol': 'TCS', 'timeframe': '5T'},
            {'symbol': 'INFY', 'timeframe': '15T'}
        ]
        
        strategies = factory.create_strategies_batch('mock_strategy', configs)
        
        assert len(strategies) == 3
        assert all(isinstance(s, MockStrategy) for s in strategies)
        assert strategies[0].symbol == Symbol('RELIANCE')
        assert strategies[1].symbol == Symbol('TCS')
        assert strategies[2].symbol == Symbol('INFY')


class TestGlobalStrategyFunctions:
    """Test global strategy factory functions."""
    
    def test_global_register_strategy(self):
        """Test global register_strategy function."""
        # Clear global registry first
        from traderx.strategy.base.factory import _global_factory
        _global_factory.registry.clear()
        
        register_strategy('global_mock', MockStrategy)
        
        assert _global_factory.registry.contains('global_mock')
    
    def test_global_create_strategy(self):
        """Test global create_strategy function."""
        from traderx.strategy.base.factory import _global_factory
        _global_factory.registry.clear()
        
        register_strategy('global_mock', MockStrategy)
        
        config = {'symbol': 'RELIANCE', 'timeframe': '1T'}
        strategy = create_strategy('global_mock', config)
        
        assert isinstance(strategy, MockStrategy)
        assert strategy.symbol == Symbol('RELIANCE')
    
    def test_global_get_available_strategies(self):
        """Test global get_available_strategies function."""
        from traderx.strategy.base.factory import _global_factory
        _global_factory.registry.clear()
        
        register_strategy('global_mock1', MockStrategy)
        register_strategy('global_mock2', AnotherMockStrategy)
        
        available = get_available_strategies()
        
        assert len(available) == 2
        assert 'global_mock1' in available
        assert 'global_mock2' in available


class TestStrategyFactoryErrorHandling:
    """Test strategy factory error handling."""
    
    def test_factory_invalid_strategy_class(self):
        """Test factory with invalid strategy class."""
        factory = StrategyFactory()
        
        # Try to register non-strategy class
        class NotAStrategy:
            pass
        
        with pytest.raises(TypeError, match="Strategy class must inherit from TraderXStrategy"):
            factory.register_strategy('invalid', NotAStrategy)
    
    def test_factory_strategy_instantiation_error(self):
        """Test factory handling strategy instantiation errors."""
        factory = StrategyFactory()
        
        class FailingStrategy(TraderXStrategy):
            def __init__(self, config):
                raise ValueError("Instantiation failed")
            
            async def initialize(self): pass
            async def on_bar(self, bar_data): pass
            async def on_tick(self, tick_data): pass
            async def on_order_update(self, order_update): pass
            async def generate_signals(self): return []
            def get_state(self): return 'INITIALIZED'
        
        factory.register_strategy('failing', FailingStrategy)
        
        with pytest.raises(ValueError, match="Instantiation failed"):
            factory.create_strategy('failing', {})
    
    def test_factory_configuration_error_handling(self):
        """Test factory configuration error handling."""
        factory = StrategyFactory()
        factory.register_strategy('mock_strategy', MockStrategy)
        
        # Test with None configuration
        with pytest.raises(TypeError):
            factory.create_strategy('mock_strategy', None)
        
        # Test with invalid configuration type
        with pytest.raises(TypeError):
            factory.create_strategy('mock_strategy', "invalid_config")
    
    def test_factory_thread_safety(self):
        """Test factory thread safety."""
        import threading
        import time
        
        factory = StrategyFactory()
        factory.register_strategy('mock_strategy', MockStrategy)
        
        results = []
        errors = []
        
        def create_strategy_worker():
            try:
                config = {'symbol': 'RELIANCE', 'timeframe': '1T'}
                strategy = factory.create_strategy('mock_strategy', config)
                results.append(strategy)
            except Exception as e:
                errors.append(e)
        
        # Create multiple threads
        threads = []
        for _ in range(10):
            thread = threading.Thread(target=create_strategy_worker)
            threads.append(thread)
            thread.start()
        
        # Wait for all threads to complete
        for thread in threads:
            thread.join()
        
        # Verify results
        assert len(errors) == 0, f"Errors occurred: {errors}"
        assert len(results) == 10
        assert all(isinstance(s, MockStrategy) for s in results)
