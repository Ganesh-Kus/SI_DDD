#!/usr/bin/env python3
"""
Test script for Pure Price Action Trading System with TradehullBroker
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from sample.pure_price_action_trading import PurePriceActionSystem
from broker.tradehull_broker import get_broker

def test_broker_integration():
    """Test the broker integration with Pure Price Action System"""
    
    print("🧪 Testing Pure Price Action System with TradehullBroker")
    print("=" * 60)
    
    try:
        # Test broker connection first
        print("1️⃣ Testing broker connection...")
        broker = get_broker()
        print(f"✅ Broker initialized: {broker.broker_name}")
        
        # Test historical data fetch
        print("\n2️⃣ Testing historical data fetch...")
        data = broker.get_historical_data(
            tradingsymbol="HEG",
            timeframe="5",
            exchange="NSE", 
            start_date="2025-07-15",
            end_date="2025-08-08"
        )
        
        if data is not None and not (hasattr(data, 'empty') and data.empty):
            print(f"✅ Historical data fetched successfully")
            print(f"Data type: {type(data)}")
            if isinstance(data, list) and len(data) > 0:
                print(f"Sample data point: {data[0]}")
                print(f"Total data points: {len(data)}")
            elif isinstance(data, dict):
                print(f"Data keys: {list(data.keys())}")
            elif hasattr(data, 'shape'):  # DataFrame-like object
                print(f"Data shape: {data.shape}")
                print(f"Columns: {list(data.columns) if hasattr(data, 'columns') else 'N/A'}")
                if hasattr(data, 'head'):
                    print(f"Sample data:\n{data.head()}")
        else:
            print("❌ No data received from broker or data is empty")
            return False
        
        # Test Pure Price Action System
        print("\n3️⃣ Testing Pure Price Action System...")
        system = PurePriceActionSystem(broker=broker)
        print("✅ Pure Price Action System initialized")
        
        # Test data conversion method
        print("\n4️⃣ Testing data conversion...")
        df = system._convert_broker_data_to_dataframe(data, "HEG")
        
        if not df.empty:
            print(f"✅ Data conversion successful")
            print(f"DataFrame shape: {df.shape}")
            print(f"Columns: {list(df.columns)}")
            print(f"Date range: {df.index[0]} to {df.index[-1]}")
            print(f"Sample data:\n{df.head()}")
        else:
            print("❌ Data conversion failed - empty DataFrame")
            return False
        
        print("\n🎉 All tests passed! The system is ready for analysis.")
        return True
        
    except Exception as e:
        print(f"❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
        return False

def run_sample_analysis():
    """Run a sample analysis to demonstrate the system"""
    
    print("\n" + "=" * 60)
    print("🚀 Running Sample Pure Price Action Analysis")
    print("=" * 60)
    
    try:
        # Initialize system
        system = PurePriceActionSystem()
        
        # Run analysis on HEG for a recent date
        result = system.run_pure_price_action_analysis(
            symbol="HEG",
            date="2025-08-08",
            show_plot=False,  # Disable plotting for test
            save_html=False   # Disable HTML saving for test
        )
        
        if result:
            print(f"\n🎯 Analysis Results:")
            print(f"   📊 Final Signal: {result['action']}")
            print(f"   💪 Confidence: {result['confidence']:.1f}%")
            print(f"   💰 Current Price: ₹{result['current_price']:.2f}")
            print(f"   📈 Total Trades: {len(result['trades'])}")
            print(f"   💵 Total P&L: ₹{result['total_profit']:,.2f}")
            
            # Show session stats
            stats = result['session_stats']
            print(f"\n📊 Session Statistics:")
            print(f"   🟢 BUY signals: {stats['buy_signals']}")
            print(f"   🔴 SELL signals: {stats['sell_signals']}")
            print(f"   🔄 HOLD signals: {stats['hold_signals']}")
            print(f"   ❌ EXIT signals: {stats['exit_signals']}")
            
            return True
        else:
            print("❌ Analysis returned no results")
            return False
            
    except Exception as e:
        print(f"❌ Analysis failed with error: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("🔬 Pure Price Action System - TradehullBroker Integration Test")
    print("=" * 70)
    
    # Run basic integration tests
    if test_broker_integration():
        print("\n✅ Integration tests passed!")
        
        # Ask user if they want to run full analysis
        response = input("\n🤔 Run full analysis? (y/n): ").lower().strip()
        if response in ['y', 'yes']:
            run_sample_analysis()
        else:
            print("📝 Skipping full analysis. Integration test completed successfully!")
    else:
        print("\n❌ Integration tests failed!")
        sys.exit(1)
