"""
Delta-Neutral LP Hedge - Main Streamlit Application

Features:
- Authentication with role-based access
- Dashboard with NAV, quota, and performance metrics
- Manual and Auto execution modes
- Real-time monitoring and triggers
- Safety checks and dry-run simulations
"""
import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
import pandas as pd
from datetime import datetime

# Import core modules
from core.auth import AuthManager, render_login_page
from core.config import config
from core.nav import unit_accounting
from core.pnl import pnl_tracker
from core.triggers import trigger_manager
from core.safety import safety_manager
from core.executor import executor, ExecutionMode

# Import integrations
from integrations.aerodrome import aerodrome_client
from integrations.hyperliquid import hyperliquid_client

# Import strategy
from strategies.recenter import recenter_strategy

# Page config
st.set_page_config(
    page_title="Delta-Neutral LP Hedge",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize session state
if 'current_position_id' not in st.session_state:
    st.session_state['current_position_id'] = "mock_position_1"

if 'auto_mode_enabled' not in st.session_state:
    st.session_state['auto_mode_enabled'] = False


def render_header():
    """Render application header."""
    col1, col2, col3 = st.columns([2, 3, 1])
    
    with col1:
        st.title("📊 Delta-Neutral LP Hedge")
    
    with col2:
        if AuthManager.is_authenticated():
            st.caption(f"👤 {AuthManager.get_current_user()} ({AuthManager.get_current_role()})")
    
    with col3:
        if AuthManager.is_authenticated():
            if st.button("🚪 Logout", use_container_width=True):
                AuthManager.logout()
                st.rerun()


def render_kpi_cards():
    """Render KPI cards at the top."""
    nav_state = unit_accounting.get_current_state()
    returns = unit_accounting.calculate_returns()
    
    # Get funding info
    funding_24h = hyperliquid_client.calculate_total_funding_accrued()
    
    col1, col2, col3, col4, col5 = st.columns(5)
    
    with col1:
        st.metric(
            label="NAV (USDC)",
            value=f"${nav_state['nav']:,.2f}",
            delta=None
        )
    
    with col2:
        st.metric(
            label="Quota Price",
            value=f"{nav_state['price']:.4f}",
            delta=f"{returns['total']:.2f}%" if returns['total'] != 0 else None
        )
    
    with col3:
        st.metric(
            label="Units",
            value=f"{nav_state['units']:.4f}",
            delta=None
        )
    
    with col4:
        st.metric(
            label="MTD / YTD",
            value=f"{returns['mtd']:.2f}%",
            delta=f"YTD: {returns['ytd']:.2f}%"
        )
    
    with col5:
        st.metric(
            label="Funding 24h",
            value=f"${funding_24h:.2f}",
            delta="Paid" if funding_24h < 0 else "Received",
            delta_color="inverse" if funding_24h < 0 else "normal"
        )


def render_quota_chart():
    """Render quota price evolution chart."""
    st.subheader("📈 Quota Evolution")
    
    df = unit_accounting.get_history_df()
    
    if len(df) > 0:
        fig = go.Figure()
        
        fig.add_trace(go.Scatter(
            x=df['timestamp'],
            y=df['price'],
            mode='lines+markers',
            name='Quota Price',
            line=dict(color='#1f77b4', width=2),
            marker=dict(size=6)
        ))
        
        fig.update_layout(
            xaxis_title="Date",
            yaxis_title="Quota Price",
            hovermode='x unified',
            height=400,
            showlegend=True
        )
        
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No quota history data available yet.")


def render_pnl_attribution():
    """Render PnL attribution chart."""
    st.subheader("💰 PnL Attribution by Protocol")
    
    attribution = pnl_tracker.calculate_attribution()
    
    if attribution:
        protocols = list(attribution.keys())
        values = [attribution[p]['total_pnl'] for p in protocols]
        
        fig = go.Figure(data=[
            go.Bar(
                x=protocols,
                y=values,
                marker_color=['#2ecc71' if v >= 0 else '#e74c3c' for v in values]
            )
        ])
        
        fig.update_layout(
            xaxis_title="Protocol",
            yaxis_title="PnL (USDC)",
            height=350,
            showlegend=False
        )
        
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No PnL data available yet.")


def render_positions_overview():
    """Render current positions overview."""
    st.subheader("📍 Current Positions")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("**LP Position (Aerodrome)**")
        position = aerodrome_client.get_position(st.session_state['current_position_id'])
        
        st.write(f"- Pool: {position.get('pool', 'N/A')}")
        st.write(f"- Liquidity: {position.get('liquidity', 0):,.0f}")
        st.write(f"- Fees Earned: ${position.get('fees_earned_usdc', 0):.2f}")
        st.write(f"- ETH Balance: {position.get('token0_balance', 0):.4f}")
        st.write(f"- BTC Balance: {position.get('token1_balance', 0):.6f}")
    
    with col2:
        st.markdown("**Short Positions (Hyperliquid)**")
        
        btc_pos = hyperliquid_client.get_position("BTC/USDC")
        eth_pos = hyperliquid_client.get_position("ETH/USDC")
        
        if btc_pos:
            st.write(f"**BTC/USDC Short**")
            st.write(f"- Size: {btc_pos['size']:.4f} BTC")
            st.write(f"- Entry: ${btc_pos['entry_price']:,.2f}")
            st.write(f"- PnL: ${btc_pos['unrealized_pnl']:.2f}")
        
        if eth_pos:
            st.write(f"**ETH/USDC Short**")
            st.write(f"- Size: {eth_pos['size']:.4f} ETH")
            st.write(f"- Entry: ${eth_pos['entry_price']:,.2f}")
            st.write(f"- PnL: ${eth_pos['unrealized_pnl']:.2f}")


def render_controls():
    """Render execution controls."""
    st.subheader("⚙️ Controls")
    
    col1, col2 = st.columns([2, 1])
    
    with col1:
        st.markdown("**Execution Mode**")
        auto_mode = st.checkbox(
            "Enable Auto Mode (execute automatically if safety checks pass)",
            value=st.session_state['auto_mode_enabled'],
            disabled=not AuthManager.can_execute()
        )
        st.session_state['auto_mode_enabled'] = auto_mode
        
        if auto_mode:
            executor.set_mode(ExecutionMode.AUTO)
            st.info("🤖 Auto mode enabled: operations will execute automatically when triggered.")
        else:
            executor.set_mode(ExecutionMode.MANUAL)
            st.info("👤 Manual mode: operations require confirmation.")
    
    with col2:
        st.markdown("**Monitoring**")
        st.write(f"Watch Interval: {config.WATCH_INTERVAL_MIN} min")
        st.write(f"Full Check: {config.CRON_FULL_CHECK_HOURS}h")


def render_action_buttons():
    """Render action buttons."""
    st.subheader("🎯 Actions")
    
    if not AuthManager.can_execute():
        st.warning("⚠️ Admin access required to execute actions.")
        return
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        if st.button("🔄 Recenter LP", use_container_width=True, type="primary"):
            with st.spinner("Preparing recenter operation..."):
                assessment = recenter_strategy.assess_situation(st.session_state['current_position_id'])
                plan = recenter_strategy.prepare_recenter_plan(assessment)
                
                st.session_state['pending_recenter'] = {
                    'assessment': assessment,
                    'plan': plan
                }
                st.rerun()
    
    with col2:
        if st.button("⚖️ Equalize Shorts Only", use_container_width=True):
            with st.spinner("Equalizing shorts..."):
                result = recenter_strategy.equalize_shorts(st.session_state['current_position_id'])
                if result['success']:
                    st.success("✅ Shorts equalized successfully!")
                else:
                    st.error(f"❌ Failed: {result.get('error', 'Unknown error')}")
    
    with col3:
        if st.button("🔍 Dry Run", use_container_width=True):
            with st.spinner("Running dry-run simulation..."):
                result = recenter_strategy.execute_recenter(
                    st.session_state['current_position_id'],
                    dry_run=True
                )
                st.session_state['dry_run_result'] = result
                st.rerun()


def render_recenter_confirmation():
    """Render recenter confirmation dialog."""
    if 'pending_recenter' not in st.session_state:
        return
    
    st.markdown("---")
    st.subheader("🔄 Recenter Confirmation")
    
    plan = st.session_state['pending_recenter']['plan']
    assessment = st.session_state['pending_recenter']['assessment']
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("**Current State**")
        st.write(f"- Current Price: {assessment['current_price']:.6f}")
        st.write(f"- Center Price: {assessment['center_price']:.6f}")
        st.write(f"- Deviation: {assessment['deviation_pct']*100:.2f}%")
    
    with col2:
        st.markdown("**Proposed Range**")
        st.write(f"- New Center: {plan['new_range']['center']:.6f}")
        st.write(f"- Lower Bound: {plan['new_range']['lower']:.6f}")
        st.write(f"- Upper Bound: {plan['new_range']['upper']:.6f}")
    
    st.markdown("**Estimated Costs**")
    st.write(f"- Gas: {plan['estimated_costs']['gas_native']:.6f} ETH")
    st.write(f"- Slippage: {plan['estimated_costs']['slippage_bps']:.1f} bps")
    st.write(f"- Total Cost: ${plan['estimated_costs']['total_cost_usdc']:.2f}")
    
    col1, col2 = st.columns(2)
    
    with col1:
        if st.button("✅ Execute Recenter", use_container_width=True, type="primary"):
            with st.spinner("Executing recenter..."):
                result = recenter_strategy.execute_recenter(
                    st.session_state['current_position_id'],
                    dry_run=False
                )
                
                if result['success']:
                    st.success("✅ Recenter executed successfully!")
                    st.session_state['current_position_id'] = result.get('new_position_id')
                    del st.session_state['pending_recenter']
                    st.rerun()
                else:
                    st.error(f"❌ Execution failed: {result.get('error', 'Unknown error')}")
    
    with col2:
        if st.button("❌ Cancel", use_container_width=True):
            del st.session_state['pending_recenter']
            st.rerun()


def render_dry_run_results():
    """Render dry-run results."""
    if 'dry_run_result' not in st.session_state:
        return
    
    st.markdown("---")
    st.subheader("🔍 Dry-Run Results")
    
    result = st.session_state['dry_run_result']
    
    if result.get('dry_run'):
        plan = result.get('plan', {})
        
        st.json(plan)
        
        if st.button("Close"):
            del st.session_state['dry_run_result']
            st.rerun()


def render_sidebar():
    """Render sidebar with settings and info."""
    with st.sidebar:
        st.header("⚙️ Settings")
        
        st.markdown("**Strategy Parameters**")
        st.write(f"Range Total: {config.RANGE_TOTAL*100:.0f}%")
        st.write(f"Recenter Trigger: {config.RECENTER_TRIGGER*100:.1f}%")
        st.write(f"Slippage Cap: {config.SLIPPAGE_BPS} bps")
        st.write(f"Cooldown: {config.COOLDOWN_HOURS}h")
        
        st.markdown("---")
        st.markdown("**API Health**")
        
        aerodrome_health = aerodrome_client.health_check()
        hyperliquid_health = hyperliquid_client.health_check()
        
        st.write(f"Aerodrome: {'✅ Healthy' if aerodrome_health else '❌ Unhealthy'}")
        st.write(f"Hyperliquid: {'✅ Healthy' if hyperliquid_health else '❌ Unhealthy'}")
        
        st.markdown("---")
        st.caption("Delta-Neutral LP Hedge v1.0")
        st.caption("Aerodrome (Base L2) + Hyperliquid")


def main():
    """Main application entry point."""
    # Check authentication
    if not AuthManager.is_authenticated():
        render_login_page()
        return
    
    # Render main app
    render_header()
    render_sidebar()
    
    st.markdown("---")
    
    # KPI Cards
    render_kpi_cards()
    
    st.markdown("---")
    
    # Charts
    col1, col2 = st.columns(2)
    
    with col1:
        render_quota_chart()
    
    with col2:
        render_pnl_attribution()
    
    st.markdown("---")
    
    # Positions
    render_positions_overview()
    
    st.markdown("---")
    
    # Controls
    render_controls()
    
    st.markdown("---")
    
    # Actions
    render_action_buttons()
    
    # Confirmation dialogs
    render_recenter_confirmation()
    render_dry_run_results()


if __name__ == "__main__":
    main()
