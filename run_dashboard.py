#!/usr/bin/env python3
"""
TraderX Dashboard Runner

This script launches the TraderX dashboard application.

Usage:
    python run_dashboard.py

Or specify a specific dashboard:
    streamlit run traderx/apps/streamlit_backtest/backtest_dashboard.py
    streamlit run traderx/apps/streamlit_live/live_dashboard.py
"""

import sys
import os
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

def main():
    """Main entry point."""
    print("🚀 Starting TraderX Dashboard...")

    # Check if streamlit is available
    try:
        import streamlit
    except ImportError:
        print("❌ Streamlit not found. Please install with: pip install streamlit")
        return

    # Set streamlit configuration
    os.environ['STREAMLIT_SERVER_HEADLESS'] = 'true'
    os.environ['STREAMLIT_SERVER_PORT'] = '8501'

    # Import and run dashboard
    try:
        from traderx.apps.dashboard_runner import main as dashboard_main
        dashboard_main()
    except Exception as e:
        print(f"❌ Failed to start dashboard: {e}")
        return

if __name__ == "__main__":
    main()
