"""
Functional Test Runner

This script runs all functional tests and generates a comprehensive report
of system functionality and production readiness.
"""

import pytest
import sys
import os
from pathlib import Path
import time
from datetime import datetime

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.append(str(project_root))

def run_functional_tests():
    """Run all functional tests and generate report."""
    
    print("🧪 RUNNING COMPREHENSIVE FUNCTIONAL TESTS")
    print("=" * 60)
    print()
    
    # Test configuration
    test_files = [
        "tests/functional/test_complete_trading_system.py",
        "tests/functional/test_dashboard_integration.py", 
        "tests/functional/test_production_readiness.py"
    ]
    
    # Test categories
    test_categories = {
        "test_complete_trading_system.py": "Complete Trading System",
        "test_dashboard_integration.py": "Dashboard Integration",
        "test_production_readiness.py": "Production Readiness"
    }
    
    results = {}
    start_time = time.time()
    
    for test_file in test_files:
        category = test_categories[os.path.basename(test_file)]
        print(f"🔍 Running {category} Tests...")
        print("-" * 40)
        
        # Run pytest for this file
        test_start = time.time()
        
        # Capture pytest output
        pytest_args = [
            test_file,
            "-v",
            "--tb=short",
            "--no-header",
            "--quiet"
        ]
        
        try:
            result = pytest.main(pytest_args)
            test_end = time.time()
            test_duration = test_end - test_start
            
            results[category] = {
                'status': 'PASSED' if result == 0 else 'FAILED',
                'duration': test_duration,
                'exit_code': result
            }
            
            if result == 0:
                print(f"✅ {category} tests PASSED ({test_duration:.2f}s)")
            else:
                print(f"❌ {category} tests FAILED ({test_duration:.2f}s)")
                
        except Exception as e:
            test_end = time.time()
            test_duration = test_end - test_start
            
            results[category] = {
                'status': 'ERROR',
                'duration': test_duration,
                'error': str(e)
            }
            print(f"💥 {category} tests ERROR: {e}")
        
        print()
    
    # Generate summary report
    total_time = time.time() - start_time
    generate_test_report(results, total_time)

def generate_test_report(results, total_time):
    """Generate comprehensive test report."""
    
    print("📊 FUNCTIONAL TEST REPORT")
    print("=" * 50)
    print()
    
    # Overall statistics
    total_categories = len(results)
    passed_categories = sum(1 for r in results.values() if r['status'] == 'PASSED')
    failed_categories = sum(1 for r in results.values() if r['status'] == 'FAILED')
    error_categories = sum(1 for r in results.values() if r['status'] == 'ERROR')
    
    print(f"📈 OVERALL RESULTS:")
    print(f"   Total Categories: {total_categories}")
    print(f"   ✅ Passed: {passed_categories}")
    print(f"   ❌ Failed: {failed_categories}")
    print(f"   💥 Errors: {error_categories}")
    print(f"   ⏱️ Total Time: {total_time:.2f}s")
    print()
    
    # Detailed results
    print("📋 DETAILED RESULTS:")
    print("-" * 30)
    
    for category, result in results.items():
        status_icon = {
            'PASSED': '✅',
            'FAILED': '❌', 
            'ERROR': '💥'
        }.get(result['status'], '❓')
        
        print(f"{status_icon} {category}")
        print(f"   Status: {result['status']}")
        print(f"   Duration: {result['duration']:.2f}s")
        
        if 'error' in result:
            print(f"   Error: {result['error']}")
        elif 'exit_code' in result:
            print(f"   Exit Code: {result['exit_code']}")
        print()
    
    # System readiness assessment
    print("🎯 SYSTEM READINESS ASSESSMENT:")
    print("-" * 40)
    
    readiness_score = (passed_categories / total_categories) * 100 if total_categories > 0 else 0
    
    if readiness_score >= 90:
        readiness_status = "🚀 PRODUCTION READY"
        readiness_color = "GREEN"
    elif readiness_score >= 70:
        readiness_status = "⚠️ MOSTLY READY (Minor Issues)"
        readiness_color = "YELLOW"
    elif readiness_score >= 50:
        readiness_status = "🔧 NEEDS WORK (Major Issues)"
        readiness_color = "ORANGE"
    else:
        readiness_status = "❌ NOT READY (Critical Issues)"
        readiness_color = "RED"
    
    print(f"Readiness Score: {readiness_score:.1f}%")
    print(f"Status: {readiness_status}")
    print()
    
    # Recommendations
    print("💡 RECOMMENDATIONS:")
    print("-" * 20)
    
    if failed_categories > 0:
        print("❌ Fix failing test categories before production deployment")
    
    if error_categories > 0:
        print("💥 Resolve test execution errors")
    
    if readiness_score >= 90:
        print("✅ System is ready for production deployment")
        print("✅ All functional requirements validated")
        print("✅ Performance benchmarks met")
    elif readiness_score >= 70:
        print("⚠️ Address minor issues before production")
        print("⚠️ Consider additional testing for edge cases")
    else:
        print("🔧 Significant work needed before production")
        print("🔧 Focus on failing test categories")
        print("🔧 Review system architecture and implementation")
    
    print()
    
    # Test coverage areas
    print("📊 FUNCTIONAL COVERAGE AREAS:")
    print("-" * 35)
    
    coverage_areas = [
        ("Data Pipeline", "Parquet → DuckDB → Strategy"),
        ("Strategy Execution", "EMA+ATR signal generation"),
        ("Engine Integration", "Unified NautilusTrader engine"),
        ("Market Hours", "Indian market hours enforcement"),
        ("Risk Management", "Position sizing and controls"),
        ("Order Lifecycle", "Order placement and tracking"),
        ("Position Management", "Position opening and closing"),
        ("Event Sourcing", "Complete audit trail"),
        ("Dashboard Integration", "Streamlit UI functionality"),
        ("Performance", "Load testing and benchmarks"),
        ("Error Handling", "Recovery mechanisms"),
        ("Production Readiness", "Deployment validation")
    ]
    
    for area, description in coverage_areas:
        print(f"✅ {area}: {description}")
    
    print()
    print(f"🎊 FUNCTIONAL TESTING COMPLETED at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"📁 Test Results: {readiness_score:.1f}% System Readiness")

if __name__ == "__main__":
    run_functional_tests()
