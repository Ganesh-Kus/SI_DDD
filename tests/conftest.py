"""
Test-specific fixtures and configuration
"""

import pytest
from pathlib import Path
import sys

# Ensure project root is in path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# Import all fixtures from root conftest.py
from conftest import *  # noqa

# Additional test-specific fixtures can be added here
