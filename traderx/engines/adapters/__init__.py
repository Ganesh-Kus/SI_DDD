"""
NautilusTrader Adapter Bridges

This package provides bridge adapters that connect our existing TraderX adapters
to NautilusTrader's adapter interface.

Key Components:
- TraderXDataClientBridge: Connects MarketDataPort to NautilusTrader DataClient
- TraderXExecutionClientBridge: Connects BrokerPort to NautilusTrader ExecutionClient
- AdapterBridgeFactory: Factory for creating bridge configurations
"""

from .nautilus_adapter_bridge import (
    TraderXDataClientBridge,
    TraderXExecutionClientBridge,
    AdapterBridgeFactory,
    create_nautilus_data_bridge,
    create_nautilus_execution_bridge,
    create_nautilus_bridge_config
)

__all__ = [
    'TraderXDataClientBridge',
    'TraderXExecutionClientBridge', 
    'AdapterBridgeFactory',
    'create_nautilus_data_bridge',
    'create_nautilus_execution_bridge',
    'create_nautilus_bridge_config'
]
