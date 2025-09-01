# TraderX Environment Setup Guide

Complete guide for setting up development and production environments for TraderX.

## 🚀 Current Environment Status (August 2024)

### ✅ Active Environment
- **Conda Environment**: `traderx` (activated across the project)
- **Python Version**: 3.11
- **Working Directory**: `/Users/ganeshkusundal/Downloads/SI_DDD`
- **.env Location**: `/Users/ganeshkusundal/Downloads/SI_DDD/.env` (project root)

### ✅ Installed Key Packages
```
dhan-tradehull    3.0.6   # Dhan broker integration
dhanhq            2.1.0   # Dhan WebSocket API
duckdb            1.2.2   # Historical data storage
pandas            2.3.1   # Data manipulation
streamlit         1.44.1  # Dashboard framework
```

### ✅ Environment Activation
```bash
# Current active environment
conda activate traderx

# Verify activation
conda info --envs  # Should show traderx with *
which python       # Should point to traderx environment
```

### 🚀 Auto-Activation Setup (Recommended)

TraderX now supports automatic environment activation when entering the project directory:

#### Option 1: Direnv (Automatic - Recommended)
```bash
# Already configured! Just cd into the project:
cd /Users/ganeshkusundal/Downloads/SI_DDD

# Environment activates automatically with status display:
# 🔥 TraderX Environment Activated!
#   📦 Conda: SITI_NEW
#   📁 Project: SI_DDD
#   🐍 Python: 3.11.12
#   📄 .env: ✅ Loaded
```

#### Option 2: Manual Activation Script
```bash
# Alternative manual activation:
cd /Users/ganeshkusundal/Downloads/SI_DDD
./activate.sh
```

### 🔧 Auto-Activation Components

#### `.envrc` File (Project Root)
- Automatically activates conda environment
- Loads environment variables from `.env`
- Displays activation status
- Approved by direnv for security

#### `activate.sh` Script (Backup)
- Manual activation alternative
- Handles different conda installation paths
- Provides detailed status information

### ⚠️ Dhan Credentials Status
The provided sandbox credentials are showing "Invalid Token" errors. This could be due to:
- **Token Expiration**: Sandbox tokens expire periodically
- **Token Format**: Multi-line tokens may need reformatting
- **Environment Variables**: Ensure proper loading from `.env` file

**Recommended Action**: Generate fresh sandbox credentials from Dhan developer portal.

---

## 🎯 Environment Options

Choose your preferred environment management:
1. **[Conda Environment](#conda-setup-recommended)** (Recommended for data science/trading)
2. **[Python venv](#python-venv-setup)** (Standard Python virtual environment)
3. **[Production Setup](#production-environment)** (Server deployment)

---

## 🐍 Conda Setup (Recommended)

### Prerequisites
- **Python 3.10** or **3.11** (tested versions)
- **Conda** or **Miniconda** installed
- **Git** for version control

### Step 1: Create Conda Environment

```bash
# Create conda environment with Python 3.11
conda create -n traderx python=3.11 -y

# Activate environment
conda activate traderx

# Verify Python version
python --version  # Should show Python 3.11.x
```

### Step 2: Install System Dependencies

#### For Linux/Ubuntu:
```bash
# Install build dependencies
sudo apt-get update
sudo apt-get install -y build-essential gcc g++ make
sudo apt-get install -y libffi-dev libssl-dev libxml2-dev libxslt1-dev
sudo apt-get install -y libblas-dev liblapack-dev libatlas-base-dev gfortran
sudo apt-get install -y redis-server  # For caching (optional)
```

#### For macOS:
```bash
# Install Xcode command line tools
xcode-select --install

# Install Homebrew (if not already installed)
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# Install dependencies
brew install gcc make libxml2 libxslt redis
```

#### For Windows:
```bash
# Install Microsoft Visual C++ Build Tools
# Download from: https://visualstudio.microsoft.com/visual-cpp-build-tools/

# Install Redis (optional, for development)
# Use Windows Subsystem for Linux (WSL) or Redis for Windows
```

### Step 3: Install TraderX Dependencies

```bash
# Navigate to project directory
cd /path/to/traderx

# Install core dependencies first
conda install -c conda-forge numpy pandas scipy matplotlib plotly -y
conda install -c conda-forge redis-py pyyaml python-dotenv requests -y

# Install development dependencies
conda install -c conda-forge pytest pytest-asyncio pytest-cov black isort mypy flake8 -y

# Install TraderX in development mode
pip install -e ".[dev,test]"

# Verify installation
python -c "import traderx; print('✅ TraderX installed successfully')"
```

### Step 4: Configure Environment Variables

```bash
# Create .env file from template
cp .env.example .env

# Edit .env file with your credentials
nano .env
```

Add your Dhan credentials:
```bash
# Dhan Broker Configuration
DHAN_CLIENT_ID=your_client_id_here
DHAN_API_TOKEN=your_api_token_here
DHAN_SANDBOX=true  # Set to false for live trading

# Database Configuration
DUCKDB_PATH=data/duckdb/bars.duckdb
PARQUET_ROOT=data/parquet

# Logging Configuration
LOG_LEVEL=INFO
LOG_FILE=logs/traderx.log
```

### Step 5: Verify Installation

```bash
# Run tests to verify setup
pytest tests/unit/ -v

# Check imports
python -c "
import nautilus_trader
import duckdb
import pandas
import streamlit
import plotly
print('✅ All dependencies installed correctly')
"

# Start development dashboard (optional)
streamlit run apps/streamlit_live/live_dashboard.py
```

---

## 🐍 Python venv Setup

### Prerequisites
- **Python 3.10** or **3.11** installed system-wide
- **pip** package manager
- **Git** for version control

### Step 1: Create Virtual Environment

```bash
# Create virtual environment
python3.11 -m venv traderx-env

# Activate environment (Linux/macOS)
source traderx-env/bin/activate

# Activate environment (Windows)
traderx-env\Scripts\activate

# Upgrade pip
pip install --upgrade pip setuptools wheel
```

### Step 2: Install Dependencies

```bash
# Navigate to project directory
cd /path/to/traderx

# Install all dependencies
pip install -e ".[dev,test]"

# Verify installation
python -c "import traderx; print('✅ TraderX installed successfully')"
```

### Step 3: Development Workflow

```bash
# Daily workflow
source traderx-env/bin/activate  # Always activate first

# Run tests
pytest

# Start development
python -m traderx.app.live

# Deactivate when done
deactivate
```

---

## 🔧 Development Tools Setup

### Code Editor Configuration

#### VS Code Setup
```bash
# Install VS Code extensions
code --install-extension ms-python.python
code --install-extension ms-python.black-formatter
code --install-extension ms-python.isort
code --install-extension ms-python.mypy-type-checker
code --install-extension ms-toolsai.jupyter

# Open project
code /path/to/traderx
```

VS Code settings (`.vscode/settings.json`):
```json
{
    "python.defaultInterpreterPath": "./traderx-env/bin/python",
    "python.formatting.provider": "black",
    "python.linting.enabled": true,
    "python.linting.mypyEnabled": true,
    "python.linting.flake8Enabled": true,
    "python.testing.pytestEnabled": true,
    "python.testing.pytestArgs": ["tests"],
    "editor.formatOnSave": true,
    "editor.codeActionsOnSave": {
        "source.organizeImports": true
    }
}
```

#### PyCharm Setup
1. Open TraderX project
2. Configure Python interpreter: File → Settings → Project → Python Interpreter
3. Select conda environment or venv
4. Enable pytest as test runner

### Pre-commit Hooks (Recommended)

```bash
# Install pre-commit
conda install -c conda-forge pre-commit -y
# OR
pip install pre-commit

# Install hooks
pre-commit install

# Run on all files (first time)
pre-commit run --all-files
```

---

## 🖥️ Production Environment

### Server Requirements
- **OS**: Ubuntu 20.04+ or CentOS 8+ (recommended)
- **RAM**: Minimum 8GB, Recommended 16GB+
- **CPU**: Minimum 4 cores, Recommended 8+ cores
- **Storage**: 100GB+ SSD for data and logs
- **Network**: Low latency connection to broker (co-located preferred)

### Production Setup Script

```bash
#!/bin/bash
# production_setup.sh

set -e
echo "🚀 Setting up TraderX production environment..."

# Update system
sudo apt-get update && sudo apt-get upgrade -y

# Install Python 3.11
sudo apt-get install -y software-properties-common
sudo add-apt-repository ppa:deadsnakes/ppa -y
sudo apt-get update
sudo apt-get install -y python3.11 python3.11-dev python3.11-venv
sudo apt-get install -y python3-pip build-essential

# Install system dependencies
sudo apt-get install -y redis-server supervisor nginx
sudo apt-get install -y htop iotop nethogs curl wget git

# Create production user
sudo useradd -m -s /bin/bash traderx
sudo usermod -aG sudo traderx

# Create directories
sudo mkdir -p /opt/traderx/{data,logs,configs,backups}
sudo mkdir -p /var/log/traderx
sudo chown -R traderx:traderx /opt/traderx /var/log/traderx

# Setup Python environment
sudo -u traderx python3.11 -m venv /opt/traderx/venv
sudo -u traderx /opt/traderx/venv/bin/pip install --upgrade pip

echo "✅ Production environment base setup completed"
echo "Next: Deploy TraderX application and configure services"
```

### Service Configuration

Create supervisor configuration (`/etc/supervisor/conf.d/traderx.conf`):
```ini
[program:traderx-live]
command=/opt/traderx/venv/bin/python -m traderx.app.live
directory=/opt/traderx
user=traderx
autostart=true
autorestart=true
redirect_stderr=true
stdout_logfile=/var/log/traderx/live.log
stdout_logfile_maxbytes=50MB
stdout_logfile_backups=10
environment=
    PYTHONPATH="/opt/traderx",
    DHAN_CLIENT_ID="%(ENV_DHAN_CLIENT_ID)s",
    DHAN_API_TOKEN="%(ENV_DHAN_API_TOKEN)s"

[program:traderx-dashboard]
command=/opt/traderx/venv/bin/streamlit run apps/streamlit_live/live_dashboard.py --server.port 8501 --server.address 0.0.0.0
directory=/opt/traderx
user=traderx
autostart=false
autorestart=true
redirect_stderr=true
stdout_logfile=/var/log/traderx/dashboard.log
```

---

## 🧪 Testing Environment

### Test Data Setup

```bash
# Create test data directories
mkdir -p data/{parquet,duckdb,test}
mkdir -p logs/test

# Set permissions
chmod -R 755 data logs

# Create test database
python -c "
import duckdb
conn = duckdb.connect('data/duckdb/test.duckdb')
conn.execute('SELECT 1')
conn.close()
print('✅ Test database created')
"
```

### Running Tests

```bash
# Run all tests
pytest

# Run specific test categories
pytest tests/unit/ -v          # Unit tests only
pytest tests/integration/ -v   # Integration tests only
pytest tests/contract/ -v      # Contract tests only
pytest -m "not slow"          # Exclude slow tests

# Run with coverage
pytest --cov=traderx --cov-report=html --cov-report=term

# Run performance tests
pytest tests/performance/ -v

# Generate coverage report
coverage html
open htmlcov/index.html  # View coverage report
```

---

## 🚨 Troubleshooting

### Common Issues

#### 1. NautilusTrader Installation Issues
```bash
# If NautilusTrader fails to install
pip install --no-binary nautilus_trader nautilus_trader

# On Apple Silicon Macs
conda install -c conda-forge rust
pip install nautilus_trader --no-binary :all:
```

#### 2. DuckDB Connection Issues
```bash
# Check DuckDB installation
python -c "import duckdb; print(duckdb.__version__)"

# Test database creation
python -c "
import duckdb
conn = duckdb.connect(':memory:')
result = conn.execute('SELECT 42').fetchone()
print(f'DuckDB test result: {result[0]}')
"
```

#### 3. Streamlit Dashboard Not Starting
```bash
# Check Streamlit installation
streamlit --version

# Test basic Streamlit app
streamlit hello

# Check port availability
netstat -tulpn | grep 8501
```

#### 4. Import Errors
```bash
# Check Python path
python -c "import sys; print(sys.path)"

# Reinstall in development mode
pip install -e . --force-reinstall

# Check specific imports
python -c "
try:
    import traderx
    print('✅ TraderX import successful')
except ImportError as e:
    print(f'❌ TraderX import failed: {e}')
"
```

### Performance Optimization

#### For Development
```bash
# Use faster test discovery
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1

# Enable parallel testing
pip install pytest-xdist
pytest -n auto  # Use all CPU cores
```

#### For Production
```bash
# Optimize Python
export PYTHONOPTIMIZE=1
export PYTHONUNBUFFERED=1

# Set memory limits
ulimit -m 16777216  # 16GB memory limit
```

---

## 📋 Environment Verification Checklist

### Development Environment
- [ ] Python 3.10+ installed and working
- [ ] Virtual environment (conda/venv) created and activated  
- [ ] All dependencies installed without errors
- [ ] Tests pass: `pytest tests/unit/ -v`
- [ ] Imports work: `python -c "import traderx"`
- [ ] Environment variables configured in `.env`
- [ ] Code editor configured with Python interpreter
- [ ] Pre-commit hooks installed (optional)

### Production Environment  
- [ ] Server meets hardware requirements
- [ ] Python 3.11 installed system-wide
- [ ] Production user account created
- [ ] Directory structure created with correct permissions
- [ ] System services (redis, supervisor) installed
- [ ] Environment variables configured securely
- [ ] Database initialized and accessible
- [ ] Network connectivity to broker tested
- [ ] Monitoring tools installed

### Testing Environment
- [ ] Test databases created
- [ ] Test data directories setup
- [ ] All test suites pass
- [ ] Coverage reports generated
- [ ] Performance benchmarks established

---

## 🔄 Environment Maintenance

### Daily Development
```bash
# Activate environment
conda activate traderx  # or source traderx-env/bin/activate

# Pull latest changes
git pull origin main

# Update dependencies (weekly)
pip install -e . --upgrade

# Run tests
pytest
```

### Weekly Maintenance
```bash
# Update conda packages
conda update --all

# Update pip packages  
pip list --outdated
pip install --upgrade package_name

# Clean up
conda clean --all
pip cache purge
```

### Environment Export/Import
```bash
# Export conda environment
conda env export > environment.yml

# Import conda environment
conda env create -f environment.yml

# Export pip requirements
pip freeze > requirements.txt

# Install from requirements
pip install -r requirements.txt
```

---

**Choose your environment setup method above and follow the complete guide for your development workflow!**
