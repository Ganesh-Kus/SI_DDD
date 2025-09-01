"""
TraderX Dashboard Theme Configuration
===================================

Modern professional theme configuration for Streamlit dashboards with 
trading platform aesthetics and advanced styling.
"""

import streamlit as st
from typing import Dict, Any

# Professional trading platform color palette
COLORS = {
    # Primary brand colors
    'primary': '#00E676',      # Bright green for success/buy
    'secondary': '#FF1744',    # Bright red for danger/sell
    'accent': '#00BCD4',       # Cyan for highlights
    'accent_2': '#FFC107',     # Amber for warnings
    
    # Dark theme backgrounds
    'bg_primary': '#0A0E1A',   # Darkest background
    'bg_secondary': '#1A1D29', # Card backgrounds
    'bg_tertiary': '#2D3748',  # Elevated surfaces
    'bg_quaternary': '#374151', # Interactive elements
    
    # Text hierarchy
    'text_primary': '#FFFFFF',   # Primary text
    'text_secondary': '#E2E8F0', # Secondary text
    'text_muted': '#94A3B8',     # Muted text
    'text_disabled': '#64748B',  # Disabled text
    
    # Status and feedback colors
    'success': '#10B981',      # Success states
    'warning': '#F59E0B',      # Warning states
    'error': '#EF4444',        # Error states
    'info': '#3B82F6',         # Info states
    
    # Trading specific colors
    'bull': '#00E676',         # Bull market/gains
    'bear': '#FF1744',         # Bear market/losses
    'neutral': '#6B7280',      # Neutral/no change
    'volume': '#8B5CF6',       # Volume bars
    
    # Chart colors
    'grid': '#374151',         # Chart grid lines
    'axis': '#6B7280',         # Axis lines
    'border': '#4B5563',       # Borders
    
    # Gradients
    'gradient_primary': 'linear-gradient(135deg, #00E676 0%, #00BCD4 100%)',
    'gradient_danger': 'linear-gradient(135deg, #FF1744 0%, #FF5722 100%)',
    'gradient_neutral': 'linear-gradient(135deg, #6B7280 0%, #9CA3AF 100%)',
}

def apply_custom_theme():
    """Apply modern trading platform theme to Streamlit app."""
    
    custom_css = f"""
    <style>
    /* Import modern fonts */
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap');
    
    /* Root variables */
    :root {{
        --primary: {COLORS['primary']};
        --secondary: {COLORS['secondary']};
        --accent: {COLORS['accent']};
        --bg-primary: {COLORS['bg_primary']};
        --bg-secondary: {COLORS['bg_secondary']};
        --text-primary: {COLORS['text_primary']};
        --border-radius: 12px;
        --shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1), 0 2px 4px -1px rgba(0, 0, 0, 0.06);
        --shadow-lg: 0 10px 15px -3px rgba(0, 0, 0, 0.1), 0 4px 6px -2px rgba(0, 0, 0, 0.05);
    }}
    
    /* Global app styling */
    .main .block-container {{
        padding-top: 1rem;
        padding-bottom: 2rem;
        max-width: 1400px;
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    }}
    
    /* Hide Streamlit branding */
    #MainMenu {{visibility: hidden;}}
    footer {{visibility: hidden;}}
    header {{visibility: hidden;}}
    
    /* Main header with glassmorphism effect */
    .trading-header {{
        background: linear-gradient(135deg, rgba(0, 230, 118, 0.1) 0%, rgba(0, 188, 212, 0.1) 100%);
        backdrop-filter: blur(20px);
        border: 1px solid rgba(255, 255, 255, 0.1);
        padding: 2rem;
        border-radius: var(--border-radius);
        margin-bottom: 2rem;
        text-align: center;
        position: relative;
        overflow: hidden;
    }}
    
    .trading-header::before {{
        content: '';
        position: absolute;
        top: 0;
        left: -100%;
        width: 100%;
        height: 100%;
        background: linear-gradient(90deg, transparent, rgba(255, 255, 255, 0.1), transparent);
        animation: shimmer 3s infinite;
    }}
    
    @keyframes shimmer {{
        0% {{ left: -100%; }}
        100% {{ left: 100%; }}
    }}
    
    /* Modern card design */
    .trading-card {{
        background: {COLORS['bg_secondary']};
        border: 1px solid {COLORS['border']};
        border-radius: var(--border-radius);
        padding: 1.5rem;
        margin-bottom: 1rem;
        box-shadow: var(--shadow);
        transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
        position: relative;
        overflow: hidden;
    }}
    
    .trading-card:hover {{
        transform: translateY(-2px);
        box-shadow: var(--shadow-lg);
        border-color: {COLORS['accent']};
    }}
    
    /* Metric cards with enhanced styling */
    [data-testid="metric-container"] {{
        background: {COLORS['bg_secondary']};
        border: 1px solid {COLORS['border']};
        border-radius: var(--border-radius);
        padding: 1.5rem;
        box-shadow: var(--shadow);
        transition: all 0.3s ease;
        position: relative;
    }}
    
    [data-testid="metric-container"]:hover {{
        transform: translateY(-1px);
        box-shadow: var(--shadow-lg);
    }}
    
    /* Enhanced buttons */
    .stButton > button {{
        background: {COLORS['gradient_primary']};
        color: white;
        border: none;
        border-radius: var(--border-radius);
        padding: 0.75rem 1.5rem;
        font-weight: 600;
        font-family: 'Inter', sans-serif;
        transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
        box-shadow: var(--shadow);
        position: relative;
        overflow: hidden;
    }}
    
    .stButton > button:hover {{
        transform: translateY(-2px);
        box-shadow: 0 8px 25px rgba(0, 230, 118, 0.3);
    }}
    
    .stButton > button:active {{
        transform: translateY(0);
    }}
    
    /* Danger button variant */
    .stButton.danger > button {{
        background: {COLORS['gradient_danger']};
    }}
    
    .stButton.danger > button:hover {{
        box-shadow: 0 8px 25px rgba(255, 23, 68, 0.3);
    }}
    
    /* Sidebar modern styling */
    .css-1d391kg, .css-1lcbmhc {{
        background: {COLORS['bg_secondary']};
        border-right: 1px solid {COLORS['border']};
    }}
    
    /* Input fields */
    .stTextInput > div > div > input,
    .stNumberInput > div > div > input,
    .stSelectbox > div > div > select {{
        background: {COLORS['bg_tertiary']};
        border: 1px solid {COLORS['border']};
        border-radius: 8px;
        color: {COLORS['text_primary']};
        font-family: 'Inter', sans-serif;
        transition: all 0.3s ease;
    }}
    
    .stTextInput > div > div > input:focus,
    .stNumberInput > div > div > input:focus,
    .stSelectbox > div > div > select:focus {{
        border-color: {COLORS['accent']};
        box-shadow: 0 0 0 3px rgba(0, 188, 212, 0.1);
    }}
    
    /* Sliders */
    .stSlider > div > div > div > div {{
        background: {COLORS['accent']};
    }}
    
    /* Tabs */
    .stTabs [data-baseweb="tab-list"] {{
        background: {COLORS['bg_secondary']};
        border-radius: var(--border-radius);
        padding: 0.25rem;
        gap: 0.25rem;
    }}
    
    .stTabs [data-baseweb="tab"] {{
        background: transparent;
        border-radius: 8px;
        color: {COLORS['text_muted']};
        font-weight: 500;
        transition: all 0.3s ease;
    }}
    
    .stTabs [aria-selected="true"] {{
        background: {COLORS['gradient_primary']};
        color: white;
    }}
    
    /* Progress bars */
    .stProgress > div > div > div > div {{
        background: {COLORS['gradient_primary']};
    }}
    
    /* Alerts and notifications */
    .stAlert {{
        border-radius: var(--border-radius);
        border: none;
        box-shadow: var(--shadow);
    }}
    
    /* Chart containers */
    .chart-container {{
        background: {COLORS['bg_secondary']};
        border: 1px solid {COLORS['border']};
        border-radius: var(--border-radius);
        padding: 1.5rem;
        margin: 1rem 0;
        box-shadow: var(--shadow);
        transition: all 0.3s ease;
    }}
    
    .chart-container:hover {{
        box-shadow: var(--shadow-lg);
    }}
    
    /* Status indicators */
    .status-indicator {{
        display: inline-block;
        width: 8px;
        height: 8px;
        border-radius: 50%;
        margin-right: 8px;
    }}
    
    .status-online {{ background: {COLORS['success']}; }}
    .status-offline {{ background: {COLORS['error']}; }}
    .status-warning {{ background: {COLORS['warning']}; }}
    
    /* Data tables */
    .stDataFrame {{
        border-radius: var(--border-radius);
        overflow: hidden;
        box-shadow: var(--shadow);
    }}
    
    /* Loading animations */
    @keyframes pulse {{
        0%, 100% {{ opacity: 1; }}
        50% {{ opacity: 0.5; }}
    }}
    
    .loading {{
        animation: pulse 2s cubic-bezier(0.4, 0, 0.6, 1) infinite;
    }}
    
    /* Responsive design */
    @media (max-width: 768px) {{
        .main .block-container {{
            padding-left: 1rem;
            padding-right: 1rem;
        }}
        
        .trading-card {{
            padding: 1rem;
        }}
    }}
    
    /* Custom scrollbar */
    ::-webkit-scrollbar {{
        width: 8px;
        height: 8px;
    }}
    
    ::-webkit-scrollbar-track {{
        background: {COLORS['bg_primary']};
    }}
    
    ::-webkit-scrollbar-thumb {{
        background: {COLORS['bg_tertiary']};
        border-radius: 4px;
    }}
    
    ::-webkit-scrollbar-thumb:hover {{
        background: {COLORS['border']};
    }}
    </style>
    """
    
    st.markdown(custom_css, unsafe_allow_html=True)

def get_plotly_theme() -> Dict[str, Any]:
    """Get modern Plotly theme configuration for trading charts."""
    return {
        'layout': {
            'paper_bgcolor': COLORS['bg_primary'],
            'plot_bgcolor': COLORS['bg_secondary'],
            'font': {
                'color': COLORS['text_primary'],
                'family': 'Inter, -apple-system, BlinkMacSystemFont, sans-serif',
                'size': 12
            },
            'colorway': [
                COLORS['primary'], COLORS['secondary'], COLORS['accent'],
                COLORS['success'], COLORS['warning'], COLORS['info'],
                COLORS['volume'], COLORS['neutral']
            ],
            'xaxis': {
                'gridcolor': COLORS['grid'],
                'linecolor': COLORS['axis'],
                'tickcolor': COLORS['axis'],
                'zerolinecolor': COLORS['axis'],
            },
            'yaxis': {
                'gridcolor': COLORS['grid'],
                'linecolor': COLORS['axis'],
                'tickcolor': COLORS['axis'],
                'zerolinecolor': COLORS['axis'],
            },
            'legend': {
                'bgcolor': 'rgba(26, 29, 41, 0.8)',
                'bordercolor': COLORS['border'],
                'borderwidth': 1,
            },
            'hoverlabel': {
                'bgcolor': COLORS['bg_tertiary'],
                'bordercolor': COLORS['border'],
                'font': {'color': COLORS['text_primary']}
            }
        }
    }

def create_status_indicator(status: str, text: str = "") -> str:
    """Create a status indicator with optional text."""
    status_class = f"status-{status.lower()}"
    return f'<span class="status-indicator {status_class}"></span>{text}'

def create_metric_card(title: str, value: str, delta: str = "", delta_color: str = "normal") -> str:
    """Create a styled metric card."""
    delta_html = ""
    if delta:
        color = COLORS['success'] if delta_color == 'normal' else COLORS['error'] if delta_color == 'inverse' else COLORS['neutral']
        delta_html = f'<div style="color: {color}; font-size: 0.9rem; margin-top: 0.5rem;">{delta}</div>'
    
    return f"""
    <div class="trading-card">
        <div style="font-size: 0.9rem; color: {COLORS['text_muted']}; margin-bottom: 0.5rem;">{title}</div>
        <div style="font-size: 2rem; font-weight: 700; color: {COLORS['text_primary']};">{value}</div>
        {delta_html}
    </div>
    """

class ThemeConfig:
    """
    Professional theme configuration for TraderX dashboards.
    Maintains backward compatibility while providing modern styling.
    """

    def __init__(self):
        # Use the new color scheme
        self.colors = {
            'primary': COLORS['primary'],
            'secondary': COLORS['secondary'],
            'positive': COLORS['bull'],
            'negative': COLORS['bear'],
            'neutral': COLORS['neutral'],
            'warning': COLORS['warning'],
            'background': COLORS['bg_primary'],
            'surface': COLORS['bg_secondary'],
            'text': COLORS['text_primary'],
            'text_secondary': COLORS['text_secondary']
        }

        # Trading-specific colors
        self.trading_colors = {
            'buy': COLORS['bull'],
            'sell': COLORS['bear'],
            'long': COLORS['bull'],
            'short': COLORS['bear'],
            'profit': COLORS['success'],
            'loss': COLORS['error'],
            'equity': COLORS['accent'],
            'drawdown': COLORS['bear'],
            'volume': COLORS['volume'],
            'support': COLORS['success'],
            'resistance': COLORS['error'],
        }

        # Plotly template configuration
        self.template = get_plotly_theme()

    def apply_streamlit_config(self):
        """Apply Streamlit page configuration with modern theme."""
        st.set_page_config(
            page_title="TraderX Dashboard",
            page_icon="📈",
            layout="wide",
            initial_sidebar_state="expanded"
        )
        
        # Apply the modern theme
        apply_custom_theme()

    def get_metric_style(self, value: float) -> str:
        """Get appropriate CSS style for metric based on value."""
        if value > 0:
            return f"color: {COLORS['success']}; font-weight: bold;"
        elif value < 0:
            return f"color: {COLORS['error']}; font-weight: bold;"
        else:
            return f"color: {COLORS['neutral']}; font-weight: bold;"

    def get_trading_color(self, trade_type: str) -> str:
        """Get appropriate color for trading-related elements."""
        return self.trading_colors.get(trade_type.lower(), self.colors['neutral'])

    def create_metric_card(self, title: str, value: Any, delta: Any = None) -> str:
        """Create HTML for a metric card with modern styling."""
        return create_metric_card(title, str(value), str(delta) if delta else "", "normal" if not delta or delta >= 0 else "inverse")