"""Paper Trading Broker Package.

This package provides:
- PaperBroker: Realistic simulation broker for testing and development
- FillEngine: Realistic order fill simulation with slippage and market impact
- OrderBook: Simulated order book for fill simulation
"""

from .paper_broker import PaperBroker

__all__ = ['PaperBroker']
