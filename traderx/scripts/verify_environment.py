#!/usr/bin/env python3
"""
TraderX Environment Verification Script

This script verifies that your environment is correctly configured for
either sandbox (development) or live (production) trading.

Usage:
    python scripts/verify_environment.py
"""

import os
import sys
from pathlib import Path
from typing import Dict, Any

# Add traderx to path
sys.path.insert(0, str(Path(__file__).parent.parent))

class EnvironmentVerifier:
    """Verifies TraderX environment configuration."""

    def __init__(self):
        self.root_dir = Path(__file__).parent.parent
        # Look for .env in project root (parent of traderx directory)
        self.project_root = self.root_dir.parent
        self.env_file = self.project_root / '.env'
        self.configs_dir = self.root_dir / 'configs'

    def verify_env_file_exists(self) -> bool:
        """Check if .env file exists."""
        if not self.env_file.exists():
            print("❌ ERROR: .env file not found!")
            print(f"   Expected location: {self.env_file}")
            print("\n   To fix:")
            print("   1. For SANDBOX (development):")
            print("      cp configs/env.example .env")
            print("   2. For LIVE (production):")
            print("      cp configs/env.live .env")
            return False
        return True

    def load_env_variables(self) -> Dict[str, str]:
        """Load environment variables from .env file."""
        env_vars = {}
        try:
            with open(self.env_file, 'r') as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#') and '=' in line:
                        key, value = line.split('=', 1)
                        env_vars[key] = value
        except Exception as e:
            print(f"❌ ERROR: Could not read .env file: {e}")
            return {}
        return env_vars

    def verify_dhan_credentials(self, env_vars: Dict[str, str]) -> bool:
        """Verify Dhan API credentials are present and valid."""
        required_keys = ['DHAN_CLIENT_ID', 'DHAN_SANDBOX']
        missing_keys = []

        for key in required_keys:
            if key not in env_vars:
                missing_keys.append(key)

        if missing_keys:
            print("❌ ERROR: Missing required Dhan credentials:")
            for key in missing_keys:
                print(f"   - {key}")
            return False

        # Verify sandbox mode is boolean
        sandbox_value = env_vars.get('DHAN_SANDBOX', '').lower()
        if sandbox_value not in ['true', 'false']:
            print("❌ ERROR: DHAN_SANDBOX must be 'true' or 'false'")
            return False

        return True

    def analyze_environment(self, env_vars: Dict[str, str]) -> Dict[str, Any]:
        """Analyze the current environment configuration."""
        analysis = {
            'is_sandbox': env_vars.get('DHAN_SANDBOX', '').lower() == 'true',
            'client_id': env_vars.get('DHAN_CLIENT_ID', 'Not set'),
            'risk_level': 'UNKNOWN',
            'recommendations': []
        }

        if analysis['is_sandbox']:
            analysis['risk_level'] = 'SAFE (Virtual Money)'
            analysis['recommendations'].extend([
                "✅ Safe for strategy development and testing",
                "✅ Unlimited virtual funds available",
                "✅ No real financial risk"
            ])
        else:
            analysis['risk_level'] = 'LIVE (Real Money)'
            analysis['recommendations'].extend([
                "⚠️  REAL MONEY TRADING - USE WITH CAUTION",
                "⚠️  Verify all risk management settings",
                "⚠️  Start with small position sizes",
                "⚠️  Monitor positions closely"
            ])

        # Check for conservative live settings
        if not analysis['is_sandbox']:
            max_pos = env_vars.get('MAX_POSITION_SIZE', 'Not set')
            if max_pos != 'Not set' and int(max_pos) > 75000:
                analysis['recommendations'].append(
                    "⚠️  Consider reducing MAX_POSITION_SIZE for live trading"
                )

        return analysis

    def print_configuration_summary(self, env_vars: Dict[str, str], analysis: Dict[str, Any]):
        """Print a comprehensive configuration summary."""
        print("\n" + "="*60)
        print("📊 TRADERX ENVIRONMENT VERIFICATION")
        print("="*60)

        # Environment Status
        if analysis['is_sandbox']:
            print("🟢 ENVIRONMENT: SANDBOX (Development/Safe)")
        else:
            print("🔴 ENVIRONMENT: LIVE (Production/Real Money)")

        print(f"🆔 CLIENT ID: {analysis['client_id']}")
        print(f"💰 RISK LEVEL: {analysis['risk_level']}")

        # Key Configuration
        print("\n⚙️  KEY SETTINGS:")
        print(f"   Market Hours: {env_vars.get('MARKET_OPEN_TIME', 'N/A')} - {env_vars.get('MARKET_CLOSE_TIME', 'N/A')}")
        print(f"   Square-off Time: {env_vars.get('SQUARE_OFF_TIME', 'N/A')}")
        print(f"   Database: {env_vars.get('DUCKDB_PATH', 'N/A')}")
        print(f"   Log Level: {env_vars.get('LOG_LEVEL', 'N/A')}")

        if not analysis['is_sandbox']:
            print(f"   Max Position Size: ₹{env_vars.get('MAX_POSITION_SIZE', 'N/A')}")
            print(f"   Max Daily Loss: ₹{env_vars.get('MAX_DAILY_LOSS', 'N/A')}")
            print(f"   Risk per Trade: {env_vars.get('RISK_PER_TRADE', 'N/A')}%")

        # Recommendations
        print("\n💡 RECOMMENDATIONS:")
        for rec in analysis['recommendations']:
            print(f"   {rec}")

        # Credential Status
        print("\n🔐 CREDENTIAL STATUS:")
        sandbox_client_id = "2505162156"
        live_client_id = "1107812420"

        current_client_id = analysis['client_id']

        if current_client_id == sandbox_client_id:
            print("   ✅ Using SANDBOX credentials")
        elif current_client_id == live_client_id:
            print("   ✅ Using LIVE credentials")
        else:
            print("   ⚠️  Using CUSTOM/UNKNOWN credentials")

        print("\n" + "="*60)

    def run_verification(self):
        """Run the complete environment verification."""
        print("🔍 Starting TraderX Environment Verification...")
        print(f"📁 Working Directory: {self.root_dir}")

        # Step 1: Check .env file
        if not self.verify_env_file_exists():
            return False

        # Step 2: Load environment variables
        env_vars = self.load_env_variables()
        if not env_vars:
            return False

        # Step 3: Verify Dhan credentials
        if not self.verify_dhan_credentials(env_vars):
            return False

        # Step 4: Analyze environment
        analysis = self.analyze_environment(env_vars)

        # Step 5: Print summary
        self.print_configuration_summary(env_vars, analysis)

        print("✅ Environment verification complete!")
        return True


def main():
    """Main entry point."""
    verifier = EnvironmentVerifier()
    success = verifier.run_verification()

    if not success:
        print("\n❌ Environment verification failed!")
        print("Please fix the issues above before proceeding.")
        sys.exit(1)
    else:
        print("\n✅ Environment is properly configured!")


if __name__ == "__main__":
    main()
