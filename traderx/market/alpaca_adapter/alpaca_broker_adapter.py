import os
import logging
from datetime import datetime
from typing import Any, AsyncIterator, Dict, List, Optional

from traderx.domain.contracts import BrokerPort
from traderx.domain.models import OrderRequest, OrderResponse, Position
from traderx.domain.value_objects import Money, Price, Quantity


class AlpacaBrokerAdapter(BrokerPort):
    """Alpaca broker adapter implementing BrokerPort (skeleton).

    Maps TraderX broker operations to Alpaca paper/live trading endpoints. Real calls
    will be implemented using `alpaca-py`/HTTP; current methods are placeholders to
    keep compile-time references stable.
    """

    def __init__(self, *, api_key: Optional[str] = None, api_secret: Optional[str] = None, base_url: Optional[str] = None):
        self._logger = logging.getLogger(__name__)
        self.api_key = api_key or os.getenv('ALPACA_API_KEY')
        self.api_secret = api_secret or os.getenv('ALPACA_API_SECRET')
        self.base_url = base_url or os.getenv('ALPACA_BASE', 'https://paper-api.alpaca.markets')

    async def place_order(self, order: OrderRequest) -> OrderResponse:
        self._logger.info(f"Alpaca place_order {order}")
        return OrderResponse(order_id="alpaca-placeholder", status="PLACED", timestamp=datetime.utcnow())

    async def modify_order(self, order_id: str, *, price: Optional[Price] = None, quantity: Optional[Quantity] = None, stop_loss: Optional[Price] = None, take_profit: Optional[Price] = None) -> OrderResponse:
        self._logger.info(f"Alpaca modify_order {order_id}")
        return OrderResponse(order_id=order_id, status="MODIFIED", timestamp=datetime.utcnow())

    async def cancel_order(self, order_id: str) -> bool:
        self._logger.info(f"Alpaca cancel_order {order_id}")
        return True

    async def get_open_positions(self) -> List[Position]:
        self._logger.info("Alpaca get_open_positions")
        return []

    async def get_balance(self) -> Money:
        self._logger.info("Alpaca get_balance")
        return Money(0, currency="USD")

    async def subscribe_order_events(self) -> AsyncIterator[Dict[str, Any]]:
        async def _empty():
            if False:  # pragma: no cover
                yield {}
        return _empty()

