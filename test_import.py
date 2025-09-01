#!/usr/bin/env python3
"""
Quick test to verify Dhan_Tradehull import works correctly.
This file can be used to test the VS Code Python interpreter configuration.
"""

try:
    from Dhan_Tradehull import Tradehull
    from dhanhq import DhanContext, FullDepth
    print("✅ All Dhan packages imported successfully!")
    print(f"Tradehull version: {Tradehull.__module__ if hasattr(Tradehull, '__module__') else 'Available'}")
except ImportError as e:
    print(f"❌ Import error: {e}")
except Exception as e:
    print(f"⚠️  Unexpected error: {e}")

