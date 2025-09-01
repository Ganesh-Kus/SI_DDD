"""
UI Components - Reusable professional UI components for TraderX dashboards.

Provides:
- Professional metric cards with animations
- Status indicators and badges
- Interactive controls and buttons
- Data tables with styling
- Alert and notification components
- Loading animations and progress bars
"""

import streamlit as st
import pandas as pd
from typing import Dict, Any, List, Optional, Union
from datetime import datetime
import time

from .theme_config import COLORS, create_status_indicator, create_metric_card


class UIComponents:
    """
    Professional UI components factory for TraderX dashboards.
    
    Provides consistent, reusable components with modern styling
    and interactive features.
    """

    @staticmethod
    def render_metric_grid(metrics: Dict[str, Dict[str, Any]], columns: int = 4):
        """
        Render a grid of professional metric cards.
        
        Args:
            metrics: Dict of metric data with title, value, delta, etc.
            columns: Number of columns in the grid
        """
        cols = st.columns(columns)
        
        for i, (key, metric_data) in enumerate(metrics.items()):
            with cols[i % columns]:
                UIComponents.render_metric_card(
                    title=metric_data.get('title', key),
                    value=metric_data.get('value', 'N/A'),
                    delta=metric_data.get('delta'),
                    delta_color=metric_data.get('delta_color', 'normal'),
                    icon=metric_data.get('icon'),
                    description=metric_data.get('description')
                )

    @staticmethod
    def render_metric_card(
        title: str,
        value: Union[str, float, int],
        delta: Optional[Union[str, float, int]] = None,
        delta_color: str = "normal",
        icon: Optional[str] = None,
        description: Optional[str] = None,
        trend_data: Optional[List[float]] = None
    ):
        """
        Render a professional metric card with optional trend sparkline.
        
        Args:
            title: Metric title
            value: Main metric value
            delta: Change/delta value
            delta_color: Color scheme for delta (normal, inverse)
            icon: Optional icon emoji
            description: Optional description text
            trend_data: Optional trend data for sparkline
        """
        # Format value
        if isinstance(value, (int, float)):
            if abs(value) >= 1000000:
                formatted_value = f"₹{value/1000000:.2f}M"
            elif abs(value) >= 1000:
                formatted_value = f"₹{value/1000:.1f}K"
            else:
                formatted_value = f"₹{value:.2f}" if isinstance(value, float) else str(value)
        else:
            formatted_value = str(value)

        # Format delta
        delta_html = ""
        if delta is not None:
            delta_symbol = "▲" if delta >= 0 else "▼"
            delta_color_code = COLORS['success'] if delta >= 0 else COLORS['error']
            if delta_color == 'inverse':
                delta_color_code = COLORS['error'] if delta >= 0 else COLORS['success']
            
            delta_html = f"""
            <div style="display: flex; align-items: center; margin-top: 0.5rem;">
                <span style="color: {delta_color_code}; font-size: 0.8rem; margin-right: 0.25rem;">{delta_symbol}</span>
                <span style="color: {delta_color_code}; font-size: 0.9rem; font-weight: 600;">{delta}</span>
            </div>
            """

        # Create trend sparkline if data provided
        trend_html = ""
        if trend_data and len(trend_data) > 1:
            # Simple ASCII sparkline
            min_val, max_val = min(trend_data), max(trend_data)
            if max_val != min_val:
                normalized = [(x - min_val) / (max_val - min_val) for x in trend_data]
                sparkline_chars = "▁▂▃▄▅▆▇█"
                sparkline = "".join(sparkline_chars[min(int(x * 7), 7)] for x in normalized)
                trend_color = COLORS['success'] if trend_data[-1] >= trend_data[0] else COLORS['error']
                trend_html = f"""
                <div style="margin-top: 0.5rem; font-family: monospace; color: {trend_color}; font-size: 0.8rem;">
                    {sparkline}
                </div>
                """

        # Icon HTML
        icon_html = f'<span style="font-size: 1.5rem; margin-right: 0.5rem;">{icon}</span>' if icon else ""

        # Description HTML
        desc_html = f'<p style="color: {COLORS["text_muted"]}; font-size: 0.8rem; margin: 0.5rem 0 0 0;">{description}</p>' if description else ""

        card_html = f"""
        <div class="trading-card" style="text-align: center; min-height: 120px; display: flex; flex-direction: column; justify-content: center;">
            <div style="display: flex; align-items: center; justify-content: center; margin-bottom: 0.5rem;">
                {icon_html}
                <h4 style="color: {COLORS['text_secondary']}; margin: 0; font-size: 0.9rem; font-weight: 500;">{title}</h4>
            </div>
            <div style="font-size: 2rem; font-weight: 700; color: {COLORS['text_primary']}; margin-bottom: 0.25rem;">
                {formatted_value}
            </div>
            {delta_html}
            {trend_html}
            {desc_html}
        </div>
        """
        
        st.markdown(card_html, unsafe_allow_html=True)

    @staticmethod
    def render_status_panel(
        title: str,
        status_items: List[Dict[str, Any]],
        show_timestamp: bool = True
    ):
        """
        Render a professional status panel with multiple status indicators.
        
        Args:
            title: Panel title
            status_items: List of status items with name, status, details
            show_timestamp: Whether to show last updated timestamp
        """
        timestamp_html = ""
        if show_timestamp:
            current_time = datetime.now().strftime("%H:%M:%S")
            timestamp_html = f"""
            <div style="text-align: right; color: {COLORS['text_muted']}; font-size: 0.8rem; margin-bottom: 1rem;">
                Last updated: {current_time}
            </div>
            """

        status_html = f"""
        <div class="trading-card">
            <h3 style="color: {COLORS['text_primary']}; margin: 0 0 1rem 0; display: flex; align-items: center;">
                <span style="margin-right: 0.5rem;">🔋</span>
                {title}
            </h3>
            {timestamp_html}
        """

        for item in status_items:
            indicator = create_status_indicator(item.get('status', 'offline'))
            status_html += f"""
            <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 0.75rem; padding: 0.5rem; background: {COLORS['bg_tertiary']}; border-radius: 8px;">
                <div style="display: flex; align-items: center;">
                    {indicator}
                    <div>
                        <div style="color: {COLORS['text_primary']}; font-weight: 500; font-size: 0.9rem;">
                            {item.get('name', 'Unknown')}
                        </div>
                        <div style="color: {COLORS['text_muted']}; font-size: 0.8rem;">
                            {item.get('details', '')}
                        </div>
                    </div>
                </div>
                <div style="color: {COLORS['text_secondary']}; font-size: 0.8rem; font-weight: 600;">
                    {item.get('value', '')}
                </div>
            </div>
            """

        status_html += "</div>"
        st.markdown(status_html, unsafe_allow_html=True)

    @staticmethod
    def render_action_buttons(
        buttons: List[Dict[str, Any]],
        columns: Optional[int] = None
    ):
        """
        Render a set of professional action buttons.
        
        Args:
            buttons: List of button configurations
            columns: Number of columns (auto if None)
        """
        if not buttons:
            return

        cols = st.columns(columns or len(buttons))
        
        for i, button_config in enumerate(buttons):
            with cols[i % len(cols)]:
                button_type = button_config.get('type', 'secondary')
                disabled = button_config.get('disabled', False)
                
                if st.button(
                    button_config.get('label', 'Button'),
                    key=button_config.get('key', f'btn_{i}'),
                    type=button_type,
                    disabled=disabled,
                    use_container_width=True,
                    help=button_config.get('help')
                ):
                    callback = button_config.get('callback')
                    if callback:
                        callback()

    @staticmethod
    def render_data_table(
        df: pd.DataFrame,
        title: str,
        height: int = 400,
        show_index: bool = False,
        highlight_columns: Optional[List[str]] = None,
        format_columns: Optional[Dict[str, str]] = None
    ):
        """
        Render a professional data table with styling.
        
        Args:
            df: DataFrame to display
            title: Table title
            height: Table height
            show_index: Whether to show index
            highlight_columns: Columns to highlight
            format_columns: Column formatting specifications
        """
        if df.empty:
            st.markdown(f"""
            <div class="trading-card" style="text-align: center; padding: 2rem;">
                <h3 style="color: {COLORS['text_primary']}; margin-bottom: 1rem;">{title}</h3>
                <p style="color: {COLORS['text_muted']};">No data available</p>
            </div>
            """, unsafe_allow_html=True)
            return

        st.markdown(f"""
        <div class="trading-card">
            <h3 style="color: {COLORS['text_primary']}; margin: 0 0 1rem 0;">{title}</h3>
        </div>
        """, unsafe_allow_html=True)

        # Apply formatting if specified
        display_df = df.copy()
        if format_columns:
            for col, fmt in format_columns.items():
                if col in display_df.columns:
                    if fmt == 'currency':
                        display_df[col] = display_df[col].apply(lambda x: f"₹{x:,.2f}" if pd.notnull(x) else "")
                    elif fmt == 'percentage':
                        display_df[col] = display_df[col].apply(lambda x: f"{x:.2%}" if pd.notnull(x) else "")
                    elif fmt == 'number':
                        display_df[col] = display_df[col].apply(lambda x: f"{x:,.0f}" if pd.notnull(x) else "")

        # Style the dataframe
        styled_df = display_df.style.set_properties(**{
            'background-color': COLORS['bg_secondary'],
            'color': COLORS['text_primary'],
            'border-color': COLORS['border']
        })

        # Highlight specific columns
        if highlight_columns:
            for col in highlight_columns:
                if col in display_df.columns:
                    styled_df = styled_df.set_properties(
                        subset=[col],
                        **{'background-color': COLORS['bg_tertiary']}
                    )

        st.dataframe(
            styled_df,
            height=height,
            use_container_width=True,
            hide_index=not show_index
        )

    @staticmethod
    def render_progress_card(
        title: str,
        current: float,
        total: float,
        unit: str = "",
        show_percentage: bool = True,
        color: str = "primary"
    ):
        """
        Render a professional progress card.
        
        Args:
            title: Progress title
            current: Current value
            total: Total/target value
            unit: Unit of measurement
            show_percentage: Whether to show percentage
            color: Color scheme
        """
        percentage = (current / total * 100) if total > 0 else 0
        color_code = COLORS.get(color, COLORS['primary'])

        progress_html = f"""
        <div class="trading-card">
            <h4 style="color: {COLORS['text_primary']}; margin: 0 0 1rem 0;">{title}</h4>
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 0.5rem;">
                <span style="color: {COLORS['text_secondary']}; font-size: 1.2rem; font-weight: 600;">
                    {current:,.0f}{unit}
                </span>
                <span style="color: {COLORS['text_muted']}; font-size: 0.9rem;">
                    / {total:,.0f}{unit}
                </span>
            </div>
        """

        if show_percentage:
            progress_html += f"""
            <div style="margin-bottom: 0.5rem;">
                <span style="color: {color_code}; font-size: 1.1rem; font-weight: 600;">
                    {percentage:.1f}%
                </span>
            </div>
            """

        progress_html += f"""
            <div style="background: {COLORS['bg_tertiary']}; border-radius: 10px; height: 8px; overflow: hidden;">
                <div style="background: {color_code}; height: 100%; width: {min(percentage, 100):.1f}%; transition: width 0.3s ease;"></div>
            </div>
        </div>
        """

        st.markdown(progress_html, unsafe_allow_html=True)

    @staticmethod
    def render_alert(
        message: str,
        alert_type: str = "info",
        dismissible: bool = False,
        icon: Optional[str] = None
    ):
        """
        Render a professional alert/notification.
        
        Args:
            message: Alert message
            alert_type: Type of alert (info, success, warning, error)
            dismissible: Whether alert can be dismissed
            icon: Optional custom icon
        """
        type_config = {
            'info': {'color': COLORS['info'], 'icon': '💡'},
            'success': {'color': COLORS['success'], 'icon': '✅'},
            'warning': {'color': COLORS['warning'], 'icon': '⚠️'},
            'error': {'color': COLORS['error'], 'icon': '❌'}
        }

        config = type_config.get(alert_type, type_config['info'])
        alert_icon = icon or config['icon']
        alert_color = config['color']

        dismiss_html = ""
        if dismissible:
            dismiss_html = f"""
            <button style="background: none; border: none; color: {COLORS['text_muted']}; cursor: pointer; font-size: 1.2rem;">
                ×
            </button>
            """

        alert_html = f"""
        <div style="
            background: linear-gradient(135deg, {alert_color}15 0%, {alert_color}05 100%);
            border: 1px solid {alert_color}40;
            border-radius: 12px;
            padding: 1rem;
            margin: 1rem 0;
            display: flex;
            align-items: center;
            justify-content: space-between;
        ">
            <div style="display: flex; align-items: center;">
                <span style="font-size: 1.2rem; margin-right: 0.75rem;">{alert_icon}</span>
                <span style="color: {COLORS['text_primary']}; font-weight: 500;">{message}</span>
            </div>
            {dismiss_html}
        </div>
        """

        st.markdown(alert_html, unsafe_allow_html=True)

    @staticmethod
    def render_loading_spinner(text: str = "Loading...", size: str = "medium"):
        """
        Render a professional loading spinner.
        
        Args:
            text: Loading text
            size: Spinner size (small, medium, large)
        """
        size_config = {
            'small': '20px',
            'medium': '40px',
            'large': '60px'
        }

        spinner_size = size_config.get(size, '40px')

        loading_html = f"""
        <div style="text-align: center; padding: 2rem;">
            <div style="
                width: {spinner_size};
                height: {spinner_size};
                border: 3px solid {COLORS['bg_tertiary']};
                border-top: 3px solid {COLORS['primary']};
                border-radius: 50%;
                animation: spin 1s linear infinite;
                margin: 0 auto 1rem auto;
            "></div>
            <p style="color: {COLORS['text_muted']}; margin: 0;">{text}</p>
        </div>
        
        <style>
        @keyframes spin {{
            0% {{ transform: rotate(0deg); }}
            100% {{ transform: rotate(360deg); }}
        }}
        </style>
        """

        st.markdown(loading_html, unsafe_allow_html=True)

    @staticmethod
    def render_info_panel(
        title: str,
        content: Union[str, Dict[str, Any]],
        collapsible: bool = True,
        expanded: bool = False
    ):
        """
        Render an information panel with optional collapsible content.
        
        Args:
            title: Panel title
            content: Panel content (string or dict)
            collapsible: Whether panel is collapsible
            expanded: Initial expanded state
        """
        if collapsible:
            with st.expander(f"ℹ️ {title}", expanded=expanded):
                if isinstance(content, dict):
                    for key, value in content.items():
                        st.markdown(f"**{key}:** {value}")
                else:
                    st.markdown(content)
        else:
            st.markdown(f"""
            <div class="trading-card">
                <h4 style="color: {COLORS['text_primary']}; margin: 0 0 1rem 0;">
                    <span style="margin-right: 0.5rem;">ℹ️</span>
                    {title}
                </h4>
                <div style="color: {COLORS['text_secondary']};">
                    {content if isinstance(content, str) else '<br>'.join([f'<strong>{k}:</strong> {v}' for k, v in content.items()])}
                </div>
            </div>
            """, unsafe_allow_html=True)

    @staticmethod
    def show_success_animation(message: str, duration: int = 3):
        """
        Show a success animation with message.
        
        Args:
            message: Success message
            duration: Animation duration in seconds
        """
        success_placeholder = st.empty()
        
        success_html = f"""
        <div style="
            position: fixed;
            top: 20px;
            right: 20px;
            background: {COLORS['success']};
            color: white;
            padding: 1rem 1.5rem;
            border-radius: 12px;
            box-shadow: 0 4px 12px rgba(16, 185, 129, 0.3);
            z-index: 1000;
            animation: slideIn 0.3s ease-out;
        ">
            <div style="display: flex; align-items: center;">
                <span style="font-size: 1.2rem; margin-right: 0.5rem;">✅</span>
                <span style="font-weight: 600;">{message}</span>
            </div>
        </div>
        
        <style>
        @keyframes slideIn {{
            from {{ transform: translateX(100%); opacity: 0; }}
            to {{ transform: translateX(0); opacity: 1; }}
        }}
        </style>
        """
        
        success_placeholder.markdown(success_html, unsafe_allow_html=True)
        time.sleep(duration)
        success_placeholder.empty()
