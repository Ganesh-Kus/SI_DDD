# Phase 6: Production Deployment & Operations

**Duration**: Week 11-12  
**Focus**: Production deployment, monitoring, documentation, and operational procedures  
**Prerequisites**: Phase 5 dashboards completed, all components integration tested

## 🎯 Objectives

### Primary Goals
- [ ] Deploy production-ready system with full monitoring
- [ ] Implement comprehensive logging, metrics, and alerting
- [ ] Create disaster recovery and business continuity procedures
- [ ] Establish operational runbooks and documentation
- [ ] Set up manual deployment procedures with validation
- [ ] Implement security hardening and compliance measures

### Success Criteria
- [ ] 99.9% uptime during market hours (09:15-15:30 IST)
- [ ] <10ms order execution latency
- [ ] Manual deployment procedures tested and validated
- [ ] Complete monitoring and alerting system
- [ ] Disaster recovery tested and documented
- [ ] Security audit passed
- [ ] Operational procedures documented and tested

## 📋 Implementation Checklist

### Step 6.1: Production Environment Setup (Day 1-2)
**Focus**: Direct deployment, environment configuration, and service management

#### 6.1.1 Production Environment Configuration
```bash
# scripts/setup_production_env.sh
#!/bin/bash
set -e

echo "🚀 Setting up TraderX production environment..."

# Create production directories
sudo mkdir -p /opt/traderx/{data,logs,configs,backups}
sudo mkdir -p /var/log/traderx
sudo mkdir -p /etc/traderx

# Set permissions
sudo chown -R $USER:$USER /opt/traderx
sudo chmod -R 755 /opt/traderx

# Install system dependencies
sudo apt-get update
sudo apt-get install -y python3.11 python3.11-dev python3-pip
sudo apt-get install -y supervisor nginx redis-server
sudo apt-get install -y build-essential libffi-dev libssl-dev

# Create virtual environment
python3.11 -m venv /opt/traderx/venv
source /opt/traderx/venv/bin/activate

# Install TraderX
pip install --upgrade pip
pip install -e /path/to/traderx

echo "✅ Production environment setup completed"
```

#### 6.1.2 Service Configuration with Supervisor
```ini
# /etc/supervisor/conf.d/traderx-live.conf
[program:traderx-live]
command=/opt/traderx/venv/bin/python -m traderx.app.live
directory=/opt/traderx
user=traderx
autostart=true
autorestart=true
redirect_stderr=true
stdout_logfile=/var/log/traderx/live.log
stdout_logfile_maxbytes=10MB
stdout_logfile_backups=5
environment=
    DHAN_CLIENT_ID="%(ENV_DHAN_CLIENT_ID)s",
    DHAN_API_TOKEN="%(ENV_DHAN_API_TOKEN)s",
    DHAN_SANDBOX="false",
    LOG_LEVEL="INFO"

[program:traderx-dashboard]
command=/opt/traderx/venv/bin/streamlit run /opt/traderx/apps/streamlit_live/live_dashboard.py --server.port 8501
directory=/opt/traderx
user=traderx
autostart=true
autorestart=true
redirect_stderr=true
stdout_logfile=/var/log/traderx/dashboard.log
stdout_logfile_maxbytes=10MB
stdout_logfile_backups=5

[group:traderx]
programs=traderx-live,traderx-dashboard
priority=999
```

#### 6.1.3 System Service Management
```bash
# scripts/service_management.sh
#!/bin/bash

start_services() {
    echo "▶️ Starting TraderX services..."
    sudo supervisorctl reread
    sudo supervisorctl update
    sudo supervisorctl start traderx:*
}

stop_services() {
    echo "⏹️ Stopping TraderX services..."
    sudo supervisorctl stop traderx:*
}

restart_services() {
    echo "🔄 Restarting TraderX services..."
    stop_services
    sleep 5
    start_services
}

status_services() {
    echo "📊 TraderX services status:"
    sudo supervisorctl status traderx:*
}

case "$1" in
    start)   start_services ;;
    stop)    stop_services ;;
    restart) restart_services ;;
    status)  status_services ;;
    *)       echo "Usage: $0 {start|stop|restart|status}" ;;
esac
```

### Step 6.2: Monitoring and Observability (Day 2-3)
**Focus**: Comprehensive monitoring, logging, and alerting

#### 6.2.1 Prometheus Metrics Implementation
```python
# traderx/infra/metrics/prometheus_metrics.py
"""
Prometheus metrics collection for trading system monitoring.
"""

from prometheus_client import Counter, Histogram, Gauge, Info, start_http_server
from datetime import datetime
from typing import Dict, Any
import asyncio

class TradingMetrics:
    """Collect and expose trading system metrics"""
    
    def __init__(self, port: int = 8000):
        self.port = port
        self._setup_metrics()
        
    def _setup_metrics(self):
        """Setup Prometheus metrics"""
        
        # Trading metrics
        self.orders_total = Counter(
            'traderx_orders_total',
            'Total number of orders placed',
            ['symbol', 'side', 'order_type', 'status']
        )
        
        self.order_latency = Histogram(
            'traderx_order_latency_seconds',
            'Order placement latency in seconds',
            ['symbol', 'order_type']
        )
        
        self.positions_current = Gauge(
            'traderx_positions_current',
            'Current number of open positions',
            ['symbol', 'side']
        )
        
        self.pnl_realized = Counter(
            'traderx_pnl_realized_total',
            'Total realized P&L in INR',
            ['symbol', 'strategy']
        )
        
        self.pnl_unrealized = Gauge(
            'traderx_pnl_unrealized_inr',
            'Current unrealized P&L in INR',
            ['symbol']
        )
        
        # System metrics
        self.market_data_ticks = Counter(
            'traderx_market_data_ticks_total',
            'Total market data ticks received',
            ['symbol', 'feed_type']
        )
        
        self.market_data_latency = Histogram(
            'traderx_market_data_latency_seconds',
            'Market data latency in seconds',
            ['symbol']
        )
        
        self.strategy_signals = Counter(
            'traderx_strategy_signals_total',
            'Total strategy signals generated',
            ['strategy', 'symbol', 'signal_type']
        )
        
        self.errors_total = Counter(
            'traderx_errors_total',
            'Total number of errors',
            ['component', 'error_type']
        )
        
        # System health
        self.system_health = Gauge(
            'traderx_system_health',
            'System health status (1=healthy, 0=unhealthy)',
            ['component']
        )
        
        self.market_hours = Gauge(
            'traderx_market_hours',
            'Market hours status (1=open, 0=closed)'
        )
        
        # System info
        self.system_info = Info(
            'traderx_system_info',
            'System information'
        )
        
        self.system_info.info({
            'version': '1.0.0',
            'python_version': '3.11',
            'environment': 'production'
        })
    
    def start_metrics_server(self):
        """Start Prometheus metrics server"""
        start_http_server(self.port)
    
    def record_order(self, symbol: str, side: str, order_type: str, status: str, latency: float = None):
        """Record order metrics"""
        self.orders_total.labels(
            symbol=symbol,
            side=side,
            order_type=order_type,
            status=status
        ).inc()
        
        if latency:
            self.order_latency.labels(
                symbol=symbol,
                order_type=order_type
            ).observe(latency)
    
    def update_position(self, symbol: str, side: str, count: int):
        """Update position metrics"""
        self.positions_current.labels(
            symbol=symbol,
            side=side
        ).set(count)
    
    def record_pnl(self, symbol: str, strategy: str, realized_pnl: float = None, unrealized_pnl: float = None):
        """Record P&L metrics"""
        if realized_pnl:
            self.pnl_realized.labels(
                symbol=symbol,
                strategy=strategy
            ).inc(realized_pnl)
        
        if unrealized_pnl is not None:
            self.pnl_unrealized.labels(symbol=symbol).set(unrealized_pnl)
    
    def record_market_data(self, symbol: str, feed_type: str, latency: float = None):
        """Record market data metrics"""
        self.market_data_ticks.labels(
            symbol=symbol,
            feed_type=feed_type
        ).inc()
        
        if latency:
            self.market_data_latency.labels(symbol=symbol).observe(latency)
    
    def record_strategy_signal(self, strategy: str, symbol: str, signal_type: str):
        """Record strategy signal metrics"""
        self.strategy_signals.labels(
            strategy=strategy,
            symbol=symbol,
            signal_type=signal_type
        ).inc()
    
    def record_error(self, component: str, error_type: str):
        """Record error metrics"""
        self.errors_total.labels(
            component=component,
            error_type=error_type
        ).inc()
    
    def update_system_health(self, component: str, healthy: bool):
        """Update system health metrics"""
        self.system_health.labels(component=component).set(1 if healthy else 0)
    
    def update_market_status(self, is_open: bool):
        """Update market hours status"""
        self.market_hours.set(1 if is_open else 0)
```

#### 6.2.2 Structured Logging System
```python
# traderx/infra/logging/structured_logger.py
"""
Structured logging system with JSON formatting for production.
"""

import logging
import json
import sys
from datetime import datetime
from typing import Dict, Any, Optional
from pythonjsonlogger import jsonlogger

class TradingLogger:
    """Structured logger for trading system"""
    
    def __init__(self, name: str = "traderx", level: str = "INFO"):
        self.logger = logging.getLogger(name)
        self.logger.setLevel(getattr(logging, level.upper()))
        
        # Prevent duplicate handlers
        if not self.logger.handlers:
            self._setup_handlers()
    
    def _setup_handlers(self):
        """Setup logging handlers"""
        
        # Console handler with JSON formatting
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.INFO)
        
        # JSON formatter for structured logging
        json_formatter = jsonlogger.JsonFormatter(
            fmt='%(asctime)s %(name)s %(levelname)s %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        console_handler.setFormatter(json_formatter)
        
        # File handler for persistent logs
        file_handler = logging.FileHandler('logs/traderx.log')
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(json_formatter)
        
        # Error file handler
        error_handler = logging.FileHandler('logs/traderx_errors.log')
        error_handler.setLevel(logging.ERROR)
        error_handler.setFormatter(json_formatter)
        
        self.logger.addHandler(console_handler)
        self.logger.addHandler(file_handler)
        self.logger.addHandler(error_handler)
    
    def info(self, message: str, **kwargs):
        """Log info message with context"""
        extra = self._create_extra(**kwargs)
        self.logger.info(message, extra=extra)
    
    def warning(self, message: str, **kwargs):
        """Log warning message with context"""
        extra = self._create_extra(**kwargs)
        self.logger.warning(message, extra=extra)
    
    def error(self, message: str, error: Exception = None, **kwargs):
        """Log error message with context"""
        extra = self._create_extra(**kwargs)
        if error:
            extra['error_type'] = type(error).__name__
            extra['error_details'] = str(error)
        self.logger.error(message, extra=extra, exc_info=error is not None)
    
    def trade_executed(self, symbol: str, side: str, quantity: int, price: float, strategy: str, **kwargs):
        """Log trade execution"""
        extra = self._create_extra(
            event_type="TRADE_EXECUTED",
            symbol=symbol,
            side=side,
            quantity=quantity,
            price=price,
            strategy=strategy,
            **kwargs
        )
        self.logger.info("Trade executed", extra=extra)
    
    def order_placed(self, order_id: str, symbol: str, side: str, quantity: int, price: float = None, **kwargs):
        """Log order placement"""
        extra = self._create_extra(
            event_type="ORDER_PLACED",
            order_id=order_id,
            symbol=symbol,
            side=side,
            quantity=quantity,
            price=price,
            **kwargs
        )
        self.logger.info("Order placed", extra=extra)
    
    def strategy_signal(self, strategy: str, symbol: str, signal_type: str, **kwargs):
        """Log strategy signal"""
        extra = self._create_extra(
            event_type="STRATEGY_SIGNAL",
            strategy=strategy,
            symbol=symbol,
            signal_type=signal_type,
            **kwargs
        )
        self.logger.info("Strategy signal generated", extra=extra)
    
    def system_event(self, event: str, component: str, **kwargs):
        """Log system event"""
        extra = self._create_extra(
            event_type="SYSTEM_EVENT",
            event=event,
            component=component,
            **kwargs
        )
        self.logger.info(f"System event: {event}", extra=extra)
    
    def _create_extra(self, **kwargs) -> Dict[str, Any]:
        """Create extra context for logging"""
        extra = {
            'timestamp': datetime.now().isoformat(),
            'service': 'traderx',
            **kwargs
        }
        return extra
```

#### 6.2.3 Alerting System
```python
# traderx/infra/alerting/alert_manager.py
"""
Alert management system for critical trading events.
"""

import asyncio
import smtplib
from email.mime.text import MimeText
from email.mime.multipart import MimeMultipart
from typing import List, Dict, Any
from enum import Enum
from dataclasses import dataclass
from datetime import datetime, timedelta

class AlertSeverity(Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"

@dataclass
class Alert:
    title: str
    message: str
    severity: AlertSeverity
    component: str
    timestamp: datetime
    resolved: bool = False
    metadata: Dict[str, Any] = None

class AlertManager:
    """Manage alerts and notifications"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.active_alerts: Dict[str, Alert] = {}
        self.alert_history: List[Alert] = []
        
        # Rate limiting
        self._last_alert_times: Dict[str, datetime] = {}
        self._rate_limit_window = timedelta(minutes=5)
    
    async def send_alert(self, alert: Alert):
        """Send alert through configured channels"""
        
        alert_key = f"{alert.component}:{alert.title}"
        
        # Rate limiting
        if self._is_rate_limited(alert_key):
            return
        
        # Store alert
        self.active_alerts[alert_key] = alert
        self.alert_history.append(alert)
        self._last_alert_times[alert_key] = alert.timestamp
        
        # Send through channels based on severity
        if alert.severity in [AlertSeverity.HIGH, AlertSeverity.CRITICAL]:
            await self._send_email_alert(alert)
            await self._send_webhook_alert(alert)
        elif alert.severity == AlertSeverity.MEDIUM:
            await self._send_webhook_alert(alert)
        
        # Log alert
        logger.warning(f"Alert: {alert.title}", 
                      severity=alert.severity.value,
                      component=alert.component,
                      message=alert.message)
    
    async def _send_email_alert(self, alert: Alert):
        """Send email alert"""
        try:
            smtp_config = self.config.get('smtp', {})
            if not smtp_config:
                return
            
            msg = MimeMultipart()
            msg['From'] = smtp_config['from_email']
            msg['To'] = ', '.join(smtp_config['to_emails'])
            msg['Subject'] = f"[{alert.severity.value}] TraderX Alert: {alert.title}"
            
            body = f"""
            Alert: {alert.title}
            Severity: {alert.severity.value}
            Component: {alert.component}
            Timestamp: {alert.timestamp}
            
            Message:
            {alert.message}
            
            Metadata:
            {alert.metadata}
            """
            
            msg.attach(MimeText(body, 'plain'))
            
            server = smtplib.SMTP(smtp_config['host'], smtp_config['port'])
            if smtp_config.get('tls'):
                server.starttls()
            if smtp_config.get('username'):
                server.login(smtp_config['username'], smtp_config['password'])
            
            server.send_message(msg)
            server.quit()
            
        except Exception as e:
            logger.error(f"Failed to send email alert: {e}")
    
    async def _send_webhook_alert(self, alert: Alert):
        """Send webhook alert (Slack, Teams, etc.)"""
        try:
            webhook_config = self.config.get('webhook', {})
            if not webhook_config:
                return
            
            payload = {
                'title': alert.title,
                'message': alert.message,
                'severity': alert.severity.value,
                'component': alert.component,
                'timestamp': alert.timestamp.isoformat(),
                'metadata': alert.metadata
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    webhook_config['url'],
                    json=payload,
                    headers=webhook_config.get('headers', {})
                ) as response:
                    if response.status != 200:
                        logger.error(f"Webhook alert failed: {response.status}")
        
        except Exception as e:
            logger.error(f"Failed to send webhook alert: {e}")
    
    def _is_rate_limited(self, alert_key: str) -> bool:
        """Check if alert is rate limited"""
        last_time = self._last_alert_times.get(alert_key)
        if last_time:
            return datetime.now() - last_time < self._rate_limit_window
        return False
    
    async def resolve_alert(self, component: str, title: str):
        """Mark alert as resolved"""
        alert_key = f"{component}:{title}"
        if alert_key in self.active_alerts:
            self.active_alerts[alert_key].resolved = True
            del self.active_alerts[alert_key]
    
    def get_active_alerts(self) -> List[Alert]:
        """Get all active alerts"""
        return list(self.active_alerts.values())


# Predefined critical alerts
class TradingAlerts:
    """Predefined trading system alerts"""
    
    @staticmethod
    def create_order_rejection_alert(symbol: str, reason: str) -> Alert:
        return Alert(
            title="Order Rejection",
            message=f"Order rejected for {symbol}: {reason}",
            severity=AlertSeverity.HIGH,
            component="EXECUTION",
            timestamp=datetime.now(),
            metadata={'symbol': symbol, 'reason': reason}
        )
    
    @staticmethod
    def create_connection_lost_alert(component: str) -> Alert:
        return Alert(
            title="Connection Lost",
            message=f"Lost connection to {component}",
            severity=AlertSeverity.CRITICAL,
            component="CONNECTIVITY",
            timestamp=datetime.now(),
            metadata={'component': component}
        )
    
    @staticmethod
    def create_high_latency_alert(latency_ms: float, threshold_ms: float) -> Alert:
        return Alert(
            title="High Latency Detected",
            message=f"Order latency {latency_ms:.2f}ms exceeds threshold {threshold_ms}ms",
            severity=AlertSeverity.MEDIUM,
            component="PERFORMANCE",
            timestamp=datetime.now(),
            metadata={'latency_ms': latency_ms, 'threshold_ms': threshold_ms}
        )
    
    @staticmethod
    def create_daily_loss_limit_alert(current_loss: float, limit: float) -> Alert:
        return Alert(
            title="Daily Loss Limit Approached",
            message=f"Current loss ₹{current_loss:,.0f} approaching limit ₹{limit:,.0f}",
            severity=AlertSeverity.CRITICAL,
            component="RISK",
            timestamp=datetime.now(),
            metadata={'current_loss': current_loss, 'limit': limit}
        )
```

### Step 6.3: Health Checks and Circuit Breakers (Day 3-4)
**Focus**: System resilience and fault tolerance

#### 6.3.1 Health Check System
```python
# traderx/infra/health/health_checks.py
"""
Comprehensive health check system for all components.
"""

import asyncio
from typing import Dict, List, Optional, Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum

class HealthStatus(Enum):
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    UNHEALTHY = "UNHEALTHY"

@dataclass
class HealthCheckResult:
    component: str
    status: HealthStatus
    message: str
    timestamp: datetime
    response_time_ms: float
    metadata: Dict[str, Any] = None

class HealthChecker:
    """Orchestrates health checks for all system components"""
    
    def __init__(self):
        self._checks: Dict[str, Callable] = {}
        self._results: Dict[str, HealthCheckResult] = {}
        self._running = False
        
    def register_check(self, name: str, check_func: Callable):
        """Register a health check function"""
        self._checks[name] = check_func
    
    async def run_all_checks(self) -> Dict[str, HealthCheckResult]:
        """Run all registered health checks"""
        results = {}
        
        for name, check_func in self._checks.items():
            try:
                start_time = datetime.now()
                result = await check_func()
                end_time = datetime.now()
                
                response_time = (end_time - start_time).total_seconds() * 1000
                
                if isinstance(result, HealthCheckResult):
                    result.response_time_ms = response_time
                    results[name] = result
                else:
                    # Convert boolean or simple result
                    status = HealthStatus.HEALTHY if result else HealthStatus.UNHEALTHY
                    results[name] = HealthCheckResult(
                        component=name,
                        status=status,
                        message="OK" if result else "Check failed",
                        timestamp=datetime.now(),
                        response_time_ms=response_time
                    )
            
            except Exception as e:
                results[name] = HealthCheckResult(
                    component=name,
                    status=HealthStatus.UNHEALTHY,
                    message=f"Health check failed: {str(e)}",
                    timestamp=datetime.now(),
                    response_time_ms=0
                )
        
        self._results = results
        return results
    
    async def start_continuous_monitoring(self, interval_seconds: int = 30):
        """Start continuous health monitoring"""
        self._running = True
        
        while self._running:
            await self.run_all_checks()
            await asyncio.sleep(interval_seconds)
    
    def stop_monitoring(self):
        """Stop continuous monitoring"""
        self._running = False
    
    def get_system_health(self) -> HealthStatus:
        """Get overall system health status"""
        if not self._results:
            return HealthStatus.UNHEALTHY
        
        unhealthy_count = sum(1 for r in self._results.values() 
                             if r.status == HealthStatus.UNHEALTHY)
        degraded_count = sum(1 for r in self._results.values() 
                            if r.status == HealthStatus.DEGRADED)
        
        if unhealthy_count > 0:
            return HealthStatus.UNHEALTHY
        elif degraded_count > 0:
            return HealthStatus.DEGRADED
        else:
            return HealthStatus.HEALTHY


# Specific health checks for trading components
class TradingHealthChecks:
    """Health checks for trading system components"""
    
    def __init__(self, container):
        self.container = container
    
    async def check_broker_connection(self) -> HealthCheckResult:
        """Check broker connectivity"""
        try:
            broker = self.container.dhan_broker_adapter()
            is_connected = broker.is_connected()
            
            if is_connected:
                # Test with balance query
                balance = await broker.get_balance()
                return HealthCheckResult(
                    component="BROKER",
                    status=HealthStatus.HEALTHY,
                    message="Broker connection healthy",
                    timestamp=datetime.now(),
                    response_time_ms=0,
                    metadata={'balance': float(balance)}
                )
            else:
                return HealthCheckResult(
                    component="BROKER",
                    status=HealthStatus.UNHEALTHY,
                    message="Broker connection failed",
                    timestamp=datetime.now(),
                    response_time_ms=0
                )
        
        except Exception as e:
            return HealthCheckResult(
                component="BROKER",
                status=HealthStatus.UNHEALTHY,
                message=f"Broker check failed: {str(e)}",
                timestamp=datetime.now(),
                response_time_ms=0
            )
    
    async def check_market_data_feed(self) -> HealthCheckResult:
        """Check market data feed health"""
        try:
            # Check if we're receiving recent market data
            duckdb_adapter = self.container.duckdb_adapter()
            
            # Query for recent data (within last 5 minutes)
            cutoff_time = datetime.now() - timedelta(minutes=5)
            recent_data_count = await duckdb_adapter.count_recent_ticks(cutoff_time)
            
            if recent_data_count > 0:
                return HealthCheckResult(
                    component="MARKET_DATA",
                    status=HealthStatus.HEALTHY,
                    message="Market data feed active",
                    timestamp=datetime.now(),
                    response_time_ms=0,
                    metadata={'recent_ticks': recent_data_count}
                )
            else:
                # Check if market is open
                market_manager = self.container.market_hours_manager()
                if market_manager.is_trading_allowed():
                    return HealthCheckResult(
                        component="MARKET_DATA",
                        status=HealthStatus.UNHEALTHY,
                        message="No recent market data during trading hours",
                        timestamp=datetime.now(),
                        response_time_ms=0
                    )
                else:
                    return HealthCheckResult(
                        component="MARKET_DATA",
                        status=HealthStatus.HEALTHY,
                        message="Market closed - no data expected",
                        timestamp=datetime.now(),
                        response_time_ms=0
                    )
        
        except Exception as e:
            return HealthCheckResult(
                component="MARKET_DATA",
                status=HealthStatus.UNHEALTHY,
                message=f"Market data check failed: {str(e)}",
                timestamp=datetime.now(),
                response_time_ms=0
            )
    
    async def check_strategy_health(self) -> HealthCheckResult:
        """Check strategy execution health"""
        try:
            # Check if strategies are running and responsive
            strategy_loader = self.container.strategy_loader()
            active_strategies = strategy_loader.get_active_strategies()
            
            healthy_strategies = 0
            total_strategies = len(active_strategies)
            
            for strategy in active_strategies:
                if hasattr(strategy, 'is_healthy') and strategy.is_healthy():
                    healthy_strategies += 1
            
            if total_strategies == 0:
                return HealthCheckResult(
                    component="STRATEGIES",
                    status=HealthStatus.DEGRADED,
                    message="No active strategies",
                    timestamp=datetime.now(),
                    response_time_ms=0
                )
            elif healthy_strategies == total_strategies:
                return HealthCheckResult(
                    component="STRATEGIES",
                    status=HealthStatus.HEALTHY,
                    message=f"All {total_strategies} strategies healthy",
                    timestamp=datetime.now(),
                    response_time_ms=0,
                    metadata={'healthy': healthy_strategies, 'total': total_strategies}
                )
            else:
                return HealthCheckResult(
                    component="STRATEGIES",
                    status=HealthStatus.DEGRADED,
                    message=f"{healthy_strategies}/{total_strategies} strategies healthy",
                    timestamp=datetime.now(),
                    response_time_ms=0,
                    metadata={'healthy': healthy_strategies, 'total': total_strategies}
                )
        
        except Exception as e:
            return HealthCheckResult(
                component="STRATEGIES",
                status=HealthStatus.UNHEALTHY,
                message=f"Strategy health check failed: {str(e)}",
                timestamp=datetime.now(),
                response_time_ms=0
            )
    
    async def check_database_connection(self) -> HealthCheckResult:
        """Check database connectivity and performance"""
        try:
            duckdb_adapter = self.container.duckdb_adapter()
            
            # Simple query to test connectivity and performance
            start_time = datetime.now()
            result = await duckdb_adapter.execute_query("SELECT 1")
            end_time = datetime.now()
            
            query_time_ms = (end_time - start_time).total_seconds() * 1000
            
            if query_time_ms < 100:  # Good performance
                status = HealthStatus.HEALTHY
                message = "Database connection healthy"
            elif query_time_ms < 1000:  # Acceptable performance
                status = HealthStatus.DEGRADED
                message = f"Database slow ({query_time_ms:.1f}ms)"
            else:  # Poor performance
                status = HealthStatus.UNHEALTHY
                message = f"Database very slow ({query_time_ms:.1f}ms)"
            
            return HealthCheckResult(
                component="DATABASE",
                status=status,
                message=message,
                timestamp=datetime.now(),
                response_time_ms=query_time_ms
            )
        
        except Exception as e:
            return HealthCheckResult(
                component="DATABASE",
                status=HealthStatus.UNHEALTHY,
                message=f"Database check failed: {str(e)}",
                timestamp=datetime.now(),
                response_time_ms=0
            )
```

### Step 6.4: Manual Deployment Procedures (Day 4-5)
**Focus**: Manual deployment scripts and procedures

#### 6.4.1 Manual Deployment Script
```bash
#!/bin/bash
# scripts/manual_deploy.sh
set -e

ENVIRONMENT=${1:-production}
echo "🚀 Manual deployment to $ENVIRONMENT..."

# Validate environment
if [[ ! "$ENVIRONMENT" =~ ^(staging|production)$ ]]; then
    echo "❌ Invalid environment: $ENVIRONMENT"
    echo "Valid environments: staging, production"
    exit 1
fi

# Load environment configuration
if [[ -f "configs/deploy/$ENVIRONMENT.env" ]]; then
    source "configs/deploy/$ENVIRONMENT.env"
else
    echo "❌ Environment configuration not found: configs/deploy/$ENVIRONMENT.env"
    exit 1
fi

# Pre-deployment checks
echo "🔍 Running pre-deployment checks..."

# Check required environment variables
if [[ -z "$DHAN_CLIENT_ID" || -z "$DHAN_API_TOKEN" ]]; then
    echo "❌ Missing required environment variables"
    exit 1
fi

# Check database connectivity
echo "📊 Checking database connectivity..."
python3 -c "
import duckdb
conn = duckdb.connect('$DUCKDB_PATH')
result = conn.execute('SELECT 1').fetchone()
print('✅ Database connection successful')
conn.close()
"

# Backup current deployment (production only)
if [[ "$ENVIRONMENT" == "production" ]]; then
    echo "💾 Creating backup..."
    BACKUP_DIR="/opt/traderx/backups/$(date +%Y%m%d_%H%M%S)"
    mkdir -p "$BACKUP_DIR"
    
    # Backup database
    cp "$DUCKDB_PATH" "$BACKUP_DIR/bars.duckdb"
    
    # Backup configuration
    cp -r /opt/traderx/configs/ "$BACKUP_DIR/"
    
    # Backup logs
    cp -r /var/log/traderx/ "$BACKUP_DIR/logs/"
    
    echo "✅ Backup created at $BACKUP_DIR"
fi

# Stop services gracefully
echo "⏹️ Stopping TraderX services..."
sudo supervisorctl stop traderx:*

# Update application code
echo "📦 Updating application code..."
cd /opt/traderx
git pull origin main
source venv/bin/activate
pip install -e . --upgrade

# Update configurations
echo "🔧 Updating configurations..."
cp configs/production/* /opt/traderx/configs/

# Database migrations (if any)
echo "🗄️ Running database migrations..."
python3 -m traderx.infra.migrations.run

# Start services
echo "▶️ Starting TraderX services..."
sudo supervisorctl start traderx:*

# Wait for services to be healthy
echo "🔍 Waiting for services to be healthy..."
sleep 30

# Health check
for i in {1..30}; do
    if curl -f http://localhost:8000/health > /dev/null 2>&1; then
        echo "✅ Health check passed"
        break
    fi
    if [[ $i -eq 30 ]]; then
        echo "❌ Health check failed after 5 minutes"
        exit 1
    fi
    echo "Waiting for health check... ($i/30)"
    sleep 10
done

# Run post-deployment tests
echo "🧪 Running post-deployment smoke tests..."
python3 scripts/smoke_tests.py

echo "✅ Deployment to $ENVIRONMENT completed successfully!"

# Send notification (if webhook configured)
if [[ -n "$WEBHOOK_URL" ]]; then
    curl -X POST "$WEBHOOK_URL" \
        -H "Content-Type: application/json" \
        -d "{\"text\":\"✅ TraderX deployed to $ENVIRONMENT successfully\"}"
fi
```

#### 6.4.2 Smoke Tests
```python
# scripts/smoke_tests.py
"""
Post-deployment smoke tests to verify system functionality.
"""

import asyncio
import sys
import requests
from datetime import datetime

def test_health_endpoint():
    """Test health endpoint is responding"""
    try:
        response = requests.get("http://localhost:8000/health", timeout=10)
        assert response.status_code == 200
        print("✅ Health endpoint test passed")
        return True
    except Exception as e:
        print(f"❌ Health endpoint test failed: {e}")
        return False

def test_metrics_endpoint():
    """Test metrics endpoint is responding"""
    try:
        response = requests.get("http://localhost:8000/metrics", timeout=10)
        assert response.status_code == 200
        assert "traderx" in response.text
        print("✅ Metrics endpoint test passed")
        return True
    except Exception as e:
        print(f"❌ Metrics endpoint test failed: {e}")
        return False

def test_dashboard_endpoint():
    """Test dashboard is accessible"""
    try:
        response = requests.get("http://localhost:8501", timeout=10)
        assert response.status_code == 200
        print("✅ Dashboard endpoint test passed")
        return True
    except Exception as e:
        print(f"❌ Dashboard endpoint test failed: {e}")
        return False

async def test_broker_connection():
    """Test broker connectivity"""
    try:
        from traderx.infra.di import Container
        container = Container()
        broker = container.dhan_broker_adapter()
        
        is_connected = broker.is_connected()
        assert is_connected, "Broker connection failed"
        
        print("✅ Broker connection test passed")
        return True
    except Exception as e:
        print(f"❌ Broker connection test failed: {e}")
        return False

async def test_database_connection():
    """Test database connectivity"""
    try:
        from traderx.infra.di import Container
        container = Container()
        duckdb_adapter = container.duckdb_adapter()
        
        result = await duckdb_adapter.execute_query("SELECT 1")
        assert result is not None
        
        print("✅ Database connection test passed")
        return True
    except Exception as e:
        print(f"❌ Database connection test failed: {e}")
        return False

async def main():
    """Run all smoke tests"""
    print("🧪 Running post-deployment smoke tests...")
    
    tests = [
        test_health_endpoint(),
        test_metrics_endpoint(), 
        test_dashboard_endpoint(),
        await test_broker_connection(),
        await test_database_connection()
    ]
    
    passed = sum(tests)
    total = len(tests)
    
    print(f"\n📊 Smoke test results: {passed}/{total} passed")
    
    if passed == total:
        print("✅ All smoke tests passed!")
        return 0
    else:
        print(f"❌ {total - passed} smoke tests failed!")
        return 1

if __name__ == "__main__":
    exit(asyncio.run(main()))
```

### Step 6.5: Documentation and Runbooks (Day 5-6)
**Focus**: Operational documentation and procedures

#### 6.5.1 Operational Runbooks
```markdown
# docs/operations/RUNBOOK.md

# TraderX Operational Runbook

## 📋 Daily Operations Checklist

### Pre-Market (08:30 - 09:15 IST)
- [ ] Check system health dashboard
- [ ] Verify broker connectivity
- [ ] Review overnight system logs
- [ ] Confirm market data feeds are active
- [ ] Validate strategy configurations
- [ ] Check risk limits and position sizes
- [ ] Verify database integrity

### Market Open (09:15 IST)
- [ ] Monitor first trades execution
- [ ] Check order latency metrics (<10ms target)
- [ ] Verify live data feeds are updating
- [ ] Confirm strategies are generating signals
- [ ] Monitor system resource usage

### During Market Hours (09:15 - 15:30 IST)
- [ ] Monitor P&L in real-time
- [ ] Watch for system alerts
- [ ] Check order rejection rates
- [ ] Monitor position sizes vs limits
- [ ] Verify stop-loss functionality

### Market Close (15:30 IST)
- [ ] Confirm all positions squared off
- [ ] Verify final P&L calculations
- [ ] Review daily trade log
- [ ] Check system performance metrics
- [ ] Archive daily logs

## 🚨 Emergency Procedures

### CRITICAL: System Failure During Trading Hours

1. **Immediate Actions** (0-2 minutes):
   ```bash
   # Emergency stop all trading
   docker exec traderx-live python -c "
   from traderx.engines.emergency import emergency_stop
   emergency_stop(reason='SYSTEM_FAILURE')
   "
   
   # Check system status
   docker-compose ps
   docker-compose logs traderx-live --tail=50
   ```

2. **Assessment** (2-5 minutes):
   - Check error logs: `tail -100 logs/traderx_errors.log`
   - Verify broker connection: `curl localhost:8000/health`
   - Check market data feed status
   - Assess current positions and risk exposure

3. **Recovery Options** (5-10 minutes):
   
   **Option A: Service Restart**
   ```bash
   # Graceful restart
   docker-compose restart traderx-live
   
   # Wait for health check
   timeout 60 bash -c 'while [[ "$(curl -s localhost:8000/health)" != "OK" ]]; do sleep 2; done'
   ```
   
   **Option B: Full Deployment Rollback**
   ```bash
   # Rollback to previous version
   ./scripts/rollback.sh production
   ```
   
   **Option C: Manual Position Management**
   ```bash
   # If automated systems fail, manually close positions
   python scripts/manual_square_off.py --all-positions
   ```

### High Latency Alert (>50ms)
1. Check network connectivity
2. Restart broker adapter
3. Switch to backup broker if available
4. Reduce strategy frequency if needed

### Daily Loss Limit Reached
1. Automatic system halt (should trigger automatically)
2. Review all trades for the day
3. Analyze what caused excessive losses
4. Adjust risk parameters if needed
5. Get approval before resuming trading

### Broker Connection Lost
1. System should automatically attempt reconnection
2. If reconnection fails after 3 attempts:
   ```bash
   # Manual broker reconnection
   docker exec traderx-live python -c "
   from traderx.market.dhan_adapter import DhanBrokerAdapter
   adapter = DhanBrokerAdapter()
   adapter.reconnect()
   "
   ```
3. If still failing, switch to backup broker
4. Contact broker support

## 📊 Monitoring and Alerting

### Key Metrics to Monitor
- Order execution latency (<10ms target)
- Daily P&L vs limits
- System resource usage (CPU <80%, Memory <80%)
- Market data feed latency
- Error rates by component

### Alert Escalation
- **L1 Alerts**: Automated response + Log
- **L2 Alerts**: Slack notification + Email
- **L3 Alerts**: Phone call + SMS
- **Critical**: Emergency contacts + Escalation matrix

## 🔧 Maintenance Procedures

### Weekly Maintenance (Weekends)
```bash
# Database maintenance
python scripts/db_maintenance.py --vacuum --analyze

# Log rotation
find logs/ -name "*.log" -mtime +7 -delete

# System updates (staging first)
./scripts/system_update.sh staging
# Test thoroughly
./scripts/system_update.sh production

# Backup verification
python scripts/verify_backups.py --days=7
```

### Monthly Maintenance
- Security updates and patches
- Performance optimization review
- Strategy performance analysis
- Risk parameter adjustment
- Disaster recovery testing

## 📞 Emergency Contacts

### Primary Team
- **Trading Team Lead**: +91-XXXX-XXXX-XX
- **DevOps Engineer**: +91-XXXX-XXXX-XX
- **Risk Manager**: +91-XXXX-XXXX-XX

### External Contacts
- **Dhan Support**: 1800-XXX-XXXX
- **Exchange Support**: 1800-XXX-XXXX
- **Infrastructure Provider**: +91-XXXX-XXXX-XX
```

## 📊 Phase 6 Deliverables

### Production Infrastructure
- [ ] Direct deployment with Supervisor service management
- [ ] Production environment setup scripts
- [ ] System service configuration and management
- [ ] Environment-specific configuration management

### Monitoring & Observability
- [ ] Prometheus metrics collection
- [ ] Grafana dashboards for system monitoring (standalone installation)
- [ ] Structured logging with JSON formatting
- [ ] Alert manager with email/Slack notifications
- [ ] Health check system with circuit breakers

### Deployment & Operations
- [ ] Manual deployment scripts with validation
- [ ] Post-deployment smoke tests
- [ ] Database migration procedures
- [ ] Backup and recovery scripts
- [ ] Service start/stop/restart procedures

### Documentation
- [ ] Operational runbooks with emergency procedures
- [ ] Manual deployment guide
- [ ] Service management documentation
- [ ] User guides for dashboards
- [ ] Troubleshooting guides

### Security & Compliance
- [ ] Security hardening checklist
- [ ] Environment variable management
- [ ] API authentication and authorization
- [ ] Audit logging for compliance
- [ ] Manual security validation procedures

### Quality Assurance
- [ ] Production monitoring dashboards
- [ ] Performance benchmarks achieved
- [ ] Disaster recovery tested
- [ ] Manual testing procedures documented
- [ ] System validation checklists

## 🎯 Go-Live Checklist

### Technical Readiness
- [ ] Production environment configured and tested
- [ ] All services running under Supervisor management
- [ ] Monitoring and alerting fully functional
- [ ] Manual backup and recovery procedures tested
- [ ] Security hardening completed
- [ ] Performance benchmarks met via manual testing
- [ ] Health check endpoints responding correctly

### Operational Readiness
- [ ] Team trained on manual operational procedures
- [ ] Emergency response procedures tested
- [ ] Manual deployment procedures documented and tested
- [ ] Support escalation matrix established
- [ ] Service management procedures validated
- [ ] Business continuity plan activated
- [ ] Regulatory compliance verified

### Business Readiness
- [ ] Risk limits configured and approved
- [ ] Trading strategies validated and approved
- [ ] Capital allocation confirmed
- [ ] Legal and compliance sign-off received
- [ ] Stakeholder communication plan executed
- [ ] Manual override procedures established

---
**Phase 6 culminates in a production-ready, monitored, and operationally sound trading system with comprehensive documentation, manual procedures, and recovery capabilities.**
