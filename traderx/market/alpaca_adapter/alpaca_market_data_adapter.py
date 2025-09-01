import os
import logging
from datetime import datetime
from typing import Any, AsyncIterator, List, Optional, Union

import pandas as pd

from traderx.domain.contracts import MarketDataPort, QuoteTick, TradeTick, Price, Instrument


class AlpacaMarketDataAdapter(MarketDataPort):
    """Alpaca market data adapter implementing MarketDataPort.

    Minimal skeleton wired for our contracts. Actual HTTP/WebSocket calls will be
    added using `alpaca-py` or REST requests. This keeps tests stable until wired.
    """

    def __init__(self, *, api_key: Optional[str] = None, api_secret: Optional[str] = None, base_url: Optional[str] = None):
        self._logger = logging.getLogger(__name__)
        self.api_key = api_key or os.getenv('ALPACA_API_KEY')
        self.api_secret = api_secret or os.getenv('ALPACA_API_SECRET')
        self.base_url = base_url or os.getenv('ALPACA_BASE', 'https://paper-api.alpaca.markets')

    async def fetch_ohlcv(self, symbol: str, timeframe: str, start: datetime, end: datetime) -> pd.DataFrame:
        """Fetch OHLCV data from Alpaca and return a normalized DataFrame.

        TODO: Implement using Alpaca historical bars endpoint and normalize columns.
        """
        self._logger.info(f"Alpaca fetch_ohlcv symbol={symbol} timeframe={timeframe} start={start} end={end}")
        # Placeholder empty DF with expected columns
        return pd.DataFrame(columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])

    async def subscribe_ticks(self, symbols: List[str]) -> AsyncIterator[Union[QuoteTick, TradeTick]]:
        """Subscribe to live ticks via Alpaca WS.

        TODO: Connect to Alpaca streaming and yield normalized ticks.
        """

        async def _empty():
            if False:  # pragma: no cover
                yield None

        return _empty()

    def get_ltp(self, symbol: str) -> Optional[Price]:
        """Return last price. TODO: query last bar or cached tick."""
        return None

    async def get_instruments(self, symbols: Optional[List[str]] = None) -> List[Instrument]:
        """Fetch Alpaca instruments (assets). TODO: call /v2/assets and map -> Instrument."""
        return []

