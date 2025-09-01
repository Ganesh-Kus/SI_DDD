"""
Strategy Factory - Creates and manages strategy instances.

Provides:
- Strategy creation from configuration
- Strategy registration and discovery
- Configuration validation
- Strategy lifecycle management
"""

import logging
from typing import Dict, Any, Type, Optional, List
from pathlib import Path

from traderx.strategy.base.contract import TraderXStrategy, StrategyConfig
from traderx.infra.events import InMemoryEventBus


class StrategyFactory:
    """
    Factory for creating and managing strategy instances.

    Supports:
    - Strategy registration and discovery
    - Configuration-driven instantiation
    - Strategy validation and health checks
    - YAML configuration loading
    """

    _strategies: Dict[str, Type[TraderXStrategy]] = {}

    def __init__(self, event_bus: Optional[InMemoryEventBus] = None):
        self.event_bus = event_bus or InMemoryEventBus()
        self.logger = logging.getLogger(__name__)
        self._register_builtin_strategies()

    @classmethod
    def register_strategy(cls, name: str, strategy_class: Type[TraderXStrategy]) -> None:
        """
        Register a strategy class with the factory.

        Args:
            name: Strategy name identifier
            strategy_class: Strategy class to register
        """
        if not issubclass(strategy_class, TraderXStrategy):
            raise ValueError(f"Strategy class {strategy_class} must inherit from TraderXStrategy")

        cls._strategies[name] = strategy_class

    @classmethod
    def get_registered_strategies(cls) -> Dict[str, Type[TraderXStrategy]]:
        """Get all registered strategy classes."""
        return cls._strategies.copy()

    def create_strategy(
        self,
        strategy_name: str,
        config: StrategyConfig,
        event_bus: Optional[InMemoryEventBus] = None
    ) -> TraderXStrategy:
        """
        Create a strategy instance.

        Args:
            strategy_name: Name of strategy to create
            config: Strategy configuration
            event_bus: Event bus for the strategy

        Returns:
            TraderXStrategy: Configured strategy instance

        Raises:
            ValueError: If strategy is not registered
        """
        if strategy_name not in self._strategies:
            available = list(self._strategies.keys())
            raise ValueError(
                f"Strategy '{strategy_name}' not registered. Available: {available}"
            )

        strategy_class = self._strategies[strategy_name]
        event_bus = event_bus or self.event_bus

        try:
            strategy = strategy_class(config, event_bus)
            self.logger.info(f"✅ Strategy {strategy_name} created for {config.symbol}")
            return strategy

        except Exception as e:
            self.logger.error(f"❌ Failed to create strategy {strategy_name}: {e}")
            raise

    def create_strategy_from_dict(
        self,
        strategy_name: str,
        config_dict: Dict[str, Any],
        event_bus: Optional[InMemoryEventBus] = None
    ) -> TraderXStrategy:
        """
        Create a strategy instance from configuration dictionary.

        Args:
            strategy_name: Name of strategy to create
            config_dict: Configuration as dictionary
            event_bus: Event bus for the strategy

        Returns:
            TraderXStrategy: Configured strategy instance
        """
        try:
            config = StrategyConfig(**config_dict)
            return self.create_strategy(strategy_name, config, event_bus)
        except Exception as e:
            self.logger.error(f"❌ Invalid configuration for strategy {strategy_name}: {e}")
            raise ValueError(f"Invalid configuration: {e}")

    def create_strategy_from_yaml(
        self,
        yaml_path: str,
        event_bus: Optional[InMemoryEventBus] = None
    ) -> TraderXStrategy:
        """
        Create a strategy instance from YAML configuration file.

        Args:
            yaml_path: Path to YAML configuration file
            event_bus: Event bus for the strategy

        Returns:
            TraderXStrategy: Configured strategy instance
        """
        try:
            import yaml
        except ImportError:
            raise ImportError("PyYAML required for YAML configuration loading")

        yaml_file = Path(yaml_path)
        if not yaml_file.exists():
            raise FileNotFoundError(f"YAML file not found: {yaml_path}")

        with open(yaml_file, 'r') as f:
            config_data = yaml.safe_load(f)

        # Extract strategy name and configuration
        strategy_name = config_data.pop('strategy_name', None)
        if not strategy_name:
            raise ValueError("YAML must contain 'strategy_name' field")

        return self.create_strategy_from_dict(strategy_name, config_data, event_bus)

    def validate_strategy_config(
        self,
        strategy_name: str,
        config: StrategyConfig
    ) -> bool:
        """
        Validate strategy configuration.

        Args:
            strategy_name: Strategy name
            config: Configuration to validate

        Returns:
            bool: True if configuration is valid
        """
        if strategy_name not in self._strategies:
            return False

        try:
            # Create strategy instance to validate config
            strategy = self.create_strategy(strategy_name, config)
            return True
        except Exception:
            return False

    def get_strategy_info(self, strategy_name: str) -> Optional[Dict[str, Any]]:
        """
        Get information about a registered strategy.

        Args:
            strategy_name: Strategy name

        Returns:
            Optional[Dict[str, Any]]: Strategy information or None if not found
        """
        if strategy_name not in self._strategies:
            return None

        strategy_class = self._strategies[strategy_name]

        return {
            "name": strategy_name,
            "class": strategy_class.__name__,
            "module": strategy_class.__module__,
            "docstring": strategy_class.__doc__ or "",
            "parameters": getattr(strategy_class, 'REQUIRED_PARAMETERS', [])
        }

    def list_available_strategies(self) -> List[Dict[str, Any]]:
        """
        List all available strategies with their information.

        Returns:
            List[Dict[str, Any]]: List of strategy information
        """
        return [
            self.get_strategy_info(name)
            for name in self._strategies.keys()
        ]

    def _register_builtin_strategies(self) -> None:
        """Register built-in strategies."""
        try:
            # Import and register EMA+ATR strategy
            from traderx.strategy.ema_atr.strategy import EMAATRStrategy
            self.register_strategy("ema_atr", EMAATRStrategy)
            self.logger.info("✅ EMA+ATR strategy registered")

        except ImportError as e:
            self.logger.warning(f"⚠️  Could not register EMA+ATR strategy: {e}")

    def create_default_config(
        self,
        strategy_name: str,
        symbol: str = "RELIANCE-EQ"
    ) -> StrategyConfig:
        """
        Create default configuration for a strategy.

        Args:
            strategy_name: Strategy name
            symbol: Trading symbol

        Returns:
            StrategyConfig: Default configuration

        Raises:
            ValueError: If strategy not found
        """
        if strategy_name not in self._strategies:
            raise ValueError(f"Strategy '{strategy_name}' not found")

        # Default configuration - can be extended by specific strategies
        return StrategyConfig(
            name=strategy_name,
            symbol=symbol,
            parameters={}
        )
