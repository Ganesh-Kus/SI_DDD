"""
Simple RSI Strategy Configuration

Configuration for the simple RSI-based trading strategy.
"""

from dataclasses import dataclass
from typing import Dict, Any
from traderx.strategy.base.contract import StrategyConfig


@dataclass
class SimpleRSIConfig(StrategyConfig):
    """
    Configuration for Simple RSI Strategy
    
    Simple strategy that:
    - Buys when RSI < oversold_threshold (default 30)
    - Sells when RSI > overbought_threshold (default 70)
    """
    
    # RSI Configuration
    rsi_period: int = 14
    oversold_threshold: float = 30.0
    overbought_threshold: float = 70.0
    
    # Position sizing
    position_size: float = 10000.0  # Fixed position size
    
    # Risk management
    stop_loss_pct: float = 2.0  # 2% stop loss
    take_profit_pct: float = 4.0  # 4% take profit
    
    # Time filters (optional)
    trading_start_time: str = "09:30"  # IST
    trading_end_time: str = "15:00"    # IST
    
    def __post_init__(self):
        """Validate configuration after initialization"""
        super().__post_init__()
        
        if self.oversold_threshold >= self.overbought_threshold:
            raise ValueError("Oversold threshold must be less than overbought threshold")
        
        if not (0 <= self.oversold_threshold <= 100):
            raise ValueError("Oversold threshold must be between 0 and 100")
            
        if not (0 <= self.overbought_threshold <= 100):
            raise ValueError("Overbought threshold must be between 0 and 100")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert configuration to dictionary"""
        return {
            'name': self.name,
            'symbol': self.symbol,
            'rsi_period': self.rsi_period,
            'oversold_threshold': self.oversold_threshold,
            'overbought_threshold': self.overbought_threshold,
            'position_size': self.position_size,
            'stop_loss_pct': self.stop_loss_pct,
            'take_profit_pct': self.take_profit_pct,
            'trading_start_time': self.trading_start_time,
            'trading_end_time': self.trading_end_time
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'SimpleRSIConfig':
        """Create configuration from dictionary"""
        return cls(**data)
    
    def get_parameters_summary(self) -> Dict[str, Any]:
        """Get a summary of key parameters for display"""
        return {
            'RSI Period': self.rsi_period,
            'Oversold': f"{self.oversold_threshold}%",
            'Overbought': f"{self.overbought_threshold}%",
            'Position Size': f"₹{self.position_size:,.0f}",
            'Stop Loss': f"{self.stop_loss_pct}%",
            'Take Profit': f"{self.take_profit_pct}%"
        }
