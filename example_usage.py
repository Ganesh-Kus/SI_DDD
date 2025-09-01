#!/usr/bin/env python3
"""
Example usage of Pure Price Action System with TradehullBroker
This demonstrates the exact usage pattern requested by the user.
"""

from broker.tradehull_broker import get_broker
from sample.pure_price_action_trading import PurePriceActionSystem

# Initialize broker (exactly as requested)
broker = get_broker()

# Test the broker's get_historical_data method (exactly as requested)
data = broker.get_historical_data(
    tradingsymbol="HEG", 
    timeframe="5", 
    exchange="NSE", 
    start_date="2025-07-15", 
    end_date="2025-08-08"
)
print("Raw broker data:")
print(data)

print("\n" + "="*50)

# Now use the Pure Price Action System with the same broker
print("Running Pure Price Action Analysis...")

# Initialize the system with the broker
system = PurePriceActionSystem(broker=broker)

# Run the analysis
result = system.run_pure_price_action_analysis(
    symbol="HEG",
    date="2025-08-08",
    show_plot=True,
    save_html=True
)

if result:
    print(f"\n🎯 Analysis completed!")
    print(f"Final signal: {result['action']} ({result['confidence']:.1f}% confidence)")
    print(f"Current price: ₹{result['current_price']:.2f}")
    print(f"Total trades: {len(result['trades'])}")
    print(f"Total P&L: ₹{result['total_profit']:,.2f}")
else:
    print("❌ Analysis failed")
