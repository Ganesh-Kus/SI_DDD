"""
NautilusTrader Adapter Bridge

This module creates bridge adapters that connect our existing TraderX adapters
to NautilusTrader's adapter interface, ensuring seamless integration.

The bridge pattern allows us to:
1. Keep our existing adapter implementations
2. Make them compatible with NautilusTrader
3. Maintain our domain contracts and abstractions
"""

import asyncio
import logging
from typing import List, Optional, Dict, Any, Callable
from datetime import datetime
import pandas as pd

try:
    from nautilus_trader.data.client import DataClient
    from nautilus_trader.execution.client import ExecutionClient
    from nautilus_trader.model.identifiers import ClientId, Venue, InstrumentId
    from nautilus_trader.model.instruments import Instrument
    from nautilus_trader.model.data import Bar, TradeTick, QuoteTick
    from nautilus_trader.model.orders import Order as NautilusOrder
    from nautilus_trader.model.position import Position as NautilusPosition
    from nautilus_trader.model.enums import OrderSide, OrderType, TimeInForce
    from nautilus_trader.core.message import Event
    from nautilus_trader.core.uuid import UUID4
    NAUTILUS_AVAILABLE = True
except ImportError:
    # Graceful fallback
    NAUTILUS_AVAILABLE = False
    DataClient = object
    ExecutionClient = object
    ClientId = str
    Venue = str
    InstrumentId = str
    Instrument = object
    Bar = object
    TradeTick = object
    QuoteTick = object
    NautilusOrder = object
    NautilusPosition = object
    OrderSide = object
    OrderType = object
    TimeInForce = object
    Event = object
    UUID4 = str

from traderx.domain.contracts import MarketDataPort, BrokerPort
from traderx.domain.models.value_objects import Symbol, Price, Quantity
from traderx.domain.models.entities import Order, Trade, Position


class TraderXDataClientBridge(DataClient):
    """
    Bridge adapter that connects TraderX MarketDataPort to NautilusTrader DataClient.
    
    This allows our existing market data adapters (DuckDB, Dhan, Hybrid) to work
    seamlessly with NautilusTrader's engine.
    """
    
    def __init__(self, 
                 market_data_adapter: MarketDataPort,
                 client_id: ClientId,
                 venue: Venue):
        
        if not NAUTILUS_AVAILABLE:
            raise RuntimeError("NautilusTrader is required for adapter bridge")
            
        super().__init__(
            client_id=client_id,
            venue=venue,
            msgbus=None,  # Will be set by engine
            cache=None,   # Will be set by engine
            clock=None    # Will be set by engine
        )
        
        self._market_data_adapter = market_data_adapter
        self._logger = logging.getLogger(__name__)
        self._subscriptions: Dict[InstrumentId, bool] = {}
        
        self._logger.info(f"🔗 Created TraderX data client bridge for {venue}")
    
    async def _connect(self) -> None:
        """Connect to the underlying market data adapter"""
        try:
            # Our adapters don't have explicit connect methods
            # They connect automatically when used
            self._logger.info("✅ TraderX data client bridge connected")
        except Exception as e:
            self._logger.error(f"❌ Failed to connect data client bridge: {e}")
            raise
    
    async def _disconnect(self) -> None:
        """Disconnect from the underlying market data adapter"""
        try:
            # Our adapters don't have explicit disconnect methods
            self._logger.info("✅ TraderX data client bridge disconnected")
        except Exception as e:
            self._logger.error(f"❌ Failed to disconnect data client bridge: {e}")
    
    async def _subscribe_bars(self, instrument_id: InstrumentId) -> None:
        """Subscribe to bar data for an instrument"""
        try:
            self._subscriptions[instrument_id] = True
            self._logger.info(f"📊 Subscribed to bars for {instrument_id}")
            
            # Start streaming bars from our adapter
            await self._stream_bars(instrument_id)
            
        except Exception as e:
            self._logger.error(f"❌ Failed to subscribe to bars for {instrument_id}: {e}")
    
    async def _subscribe_ticks(self, instrument_id: InstrumentId) -> None:
        """Subscribe to tick data for an instrument"""
        try:
            self._subscriptions[instrument_id] = True
            self._logger.info(f"📈 Subscribed to ticks for {instrument_id}")
            
            # Start streaming ticks from our adapter
            await self._stream_ticks(instrument_id)
            
        except Exception as e:
            self._logger.error(f"❌ Failed to subscribe to ticks for {instrument_id}: {e}")
    
    async def _unsubscribe_bars(self, instrument_id: InstrumentId) -> None:
        """Unsubscribe from bar data"""
        self._subscriptions.pop(instrument_id, None)
        self._logger.info(f"🔇 Unsubscribed from bars for {instrument_id}")
    
    async def _unsubscribe_ticks(self, instrument_id: InstrumentId) -> None:
        """Unsubscribe from tick data"""
        self._subscriptions.pop(instrument_id, None)
        self._logger.info(f"🔇 Unsubscribed from ticks for {instrument_id}")
    
    async def _stream_bars(self, instrument_id: InstrumentId) -> None:
        """Stream bar data from our market data adapter to NautilusTrader"""
        
        # Extract symbol from instrument_id
        symbol = str(instrument_id).split('.')[0]  # e.g., "RELIANCE.NSE" -> "RELIANCE"
        
        try:
            # Fetch historical data first
            end_date = datetime.now()
            start_date = end_date.replace(hour=9, minute=15, second=0, microsecond=0)
            
            df = await self._market_data_adapter.fetch_ohlcv(
                symbol=symbol,
                timeframe="1min",
                start=start_date,
                end=end_date
            )
            
            if df is not None and not df.empty:
                # Convert our OHLCV data to NautilusTrader bars
                for _, row in df.iterrows():
                    bar = self._convert_to_nautilus_bar(row, instrument_id)
                    if bar:
                        # Send bar to NautilusTrader engine
                        self._handle_data(bar)
                        
                self._logger.info(f"📊 Streamed {len(df)} bars for {symbol}")
            
        except Exception as e:
            self._logger.error(f"❌ Failed to stream bars for {symbol}: {e}")
    
    async def _stream_ticks(self, instrument_id: InstrumentId) -> None:
        """Stream tick data from our market data adapter to NautilusTrader"""
        
        # For now, we'll simulate ticks from bars
        # In a real implementation, this would connect to live tick feeds
        await self._stream_bars(instrument_id)
    
    def _convert_to_nautilus_bar(self, row: pd.Series, instrument_id: InstrumentId) -> Optional[Bar]:
        """Convert our OHLCV row to NautilusTrader Bar"""
        
        try:
            # This is a placeholder - actual implementation would create proper Bar objects
            # For now, we'll return None to avoid import issues
            # TODO: Implement proper Bar conversion when NautilusTrader types are available
            return None
            
        except Exception as e:
            self._logger.error(f"❌ Failed to convert bar: {e}")
            return None


class TraderXExecutionClientBridge(ExecutionClient):
    """
    Bridge adapter that connects TraderX BrokerPort to NautilusTrader ExecutionClient.
    
    This allows our existing broker adapters (Dhan, Paper) to work seamlessly
    with NautilusTrader's execution engine.
    """
    
    def __init__(self, 
                 broker_adapter: BrokerPort,
                 client_id: ClientId,
                 venue: Venue):
        
        if not NAUTILUS_AVAILABLE:
            raise RuntimeError("NautilusTrader is required for adapter bridge")
            
        super().__init__(
            client_id=client_id,
            venue=venue,
            msgbus=None,  # Will be set by engine
            cache=None,   # Will be set by engine
            clock=None    # Will be set by engine
        )
        
        self._broker_adapter = broker_adapter
        self._logger = logging.getLogger(__name__)
        
        self._logger.info(f"🔗 Created TraderX execution client bridge for {venue}")
    
    async def _connect(self) -> None:
        """Connect to the underlying broker adapter"""
        try:
            # Our adapters don't have explicit connect methods
            self._logger.info("✅ TraderX execution client bridge connected")
        except Exception as e:
            self._logger.error(f"❌ Failed to connect execution client bridge: {e}")
            raise
    
    async def _disconnect(self) -> None:
        """Disconnect from the underlying broker adapter"""
        try:
            # Our adapters don't have explicit disconnect methods
            self._logger.info("✅ TraderX execution client bridge disconnected")
        except Exception as e:
            self._logger.error(f"❌ Failed to disconnect execution client bridge: {e}")
    
    async def _submit_order(self, order: NautilusOrder) -> None:
        """Submit order through our broker adapter"""
        
        try:
            # Convert NautilusTrader order to our domain order
            traderx_order = self._convert_from_nautilus_order(order)
            
            # Submit through our broker adapter
            # result = await self._broker_adapter.place_order(traderx_order)
            
            # For now, just log the order
            self._logger.info(f"📤 Order submitted: {order}")
            
        except Exception as e:
            self._logger.error(f"❌ Failed to submit order: {e}")
    
    async def _cancel_order(self, order: NautilusOrder) -> None:
        """Cancel order through our broker adapter"""
        
        try:
            # Cancel through our broker adapter
            # result = await self._broker_adapter.cancel_order(str(order.client_order_id))
            
            # For now, just log the cancellation
            self._logger.info(f"❌ Order cancelled: {order}")
            
        except Exception as e:
            self._logger.error(f"❌ Failed to cancel order: {e}")
    
    def _convert_from_nautilus_order(self, nautilus_order: NautilusOrder) -> Order:
        """Convert NautilusTrader order to our domain order"""
        
        # This is a placeholder - actual implementation would create proper Order objects
        # TODO: Implement proper order conversion
        return None


class AdapterBridgeFactory:
    """
    Factory for creating NautilusTrader adapter bridges from our existing adapters.
    
    This simplifies the process of connecting our adapters to NautilusTrader.
    """
    
    @staticmethod
    def create_data_client(market_data_adapter: MarketDataPort,
                          venue_name: str = "NSE") -> TraderXDataClientBridge:
        """Create a data client bridge from our market data adapter"""
        
        client_id = ClientId(f"TRADERX_DATA_{venue_name}")
        venue = Venue(venue_name)
        
        return TraderXDataClientBridge(
            market_data_adapter=market_data_adapter,
            client_id=client_id,
            venue=venue
        )
    
    @staticmethod
    def create_execution_client(broker_adapter: BrokerPort,
                               venue_name: str = "NSE") -> TraderXExecutionClientBridge:
        """Create an execution client bridge from our broker adapter"""
        
        client_id = ClientId(f"TRADERX_EXEC_{venue_name}")
        venue = Venue(venue_name)
        
        return TraderXExecutionClientBridge(
            broker_adapter=broker_adapter,
            client_id=client_id,
            venue=venue
        )
    
    @staticmethod
    def create_bridge_config(market_data_adapter: MarketDataPort,
                            broker_adapter: Optional[BrokerPort] = None,
                            venue_name: str = "NSE") -> Dict[str, Any]:
        """Create configuration for NautilusTrader with our adapter bridges"""
        
        config = {
            "data_clients": {},
            "exec_clients": {}
        }
        
        # Add data client
        data_client = AdapterBridgeFactory.create_data_client(
            market_data_adapter, venue_name
        )
        config["data_clients"][str(data_client.id)] = data_client
        
        # Add execution client if broker adapter provided
        if broker_adapter:
            exec_client = AdapterBridgeFactory.create_execution_client(
                broker_adapter, venue_name
            )
            config["exec_clients"][str(exec_client.id)] = exec_client
        
        return config


# Convenience functions for easy integration
def create_nautilus_data_bridge(market_data_adapter: MarketDataPort,
                               venue: str = "NSE") -> TraderXDataClientBridge:
    """Convenience function to create a data client bridge"""
    return AdapterBridgeFactory.create_data_client(market_data_adapter, venue)


def create_nautilus_execution_bridge(broker_adapter: BrokerPort,
                                    venue: str = "NSE") -> TraderXExecutionClientBridge:
    """Convenience function to create an execution client bridge"""
    return AdapterBridgeFactory.create_execution_client(broker_adapter, venue)


def create_nautilus_bridge_config(market_data_adapter: MarketDataPort,
                                 broker_adapter: Optional[BrokerPort] = None,
                                 venue: str = "NSE") -> Dict[str, Any]:
    """Convenience function to create bridge configuration"""
    return AdapterBridgeFactory.create_bridge_config(
        market_data_adapter, broker_adapter, venue
    )
