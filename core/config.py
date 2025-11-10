"""
Configuration module - loads and manages all application settings from environment variables.
"""
import os
import json
from typing import Dict, Any
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Try to import streamlit for secrets support
try:
    import streamlit as st
    HAS_STREAMLIT = True
except ImportError:
    HAS_STREAMLIT = False

def get_config_value(key: str, default: str = "") -> str:
    """Get config value from Streamlit secrets or environment variables."""
    if HAS_STREAMLIT and hasattr(st, 'secrets') and key in st.secrets:
        return str(st.secrets[key])
    return os.getenv(key, default)


class Config:
    """Central configuration class for the application."""
    
    # Application settings
    APP_ENV: str = get_config_value("APP_ENV", "development")
    STREAMLIT_SECRET_KEY: str = get_config_value("STREAMLIT_SECRET_KEY", "default-secret-key")
    
    # Authentication
    AUTH_USERS_JSON: str = get_config_value("AUTH_USERS_JSON", '{"admin":"$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewY5NU7qRVBQPnQm"}')  # default: admin/admin
    
    @staticmethod
    def get_auth_users() -> Dict[str, str]:
        """Parse and return authentication users dictionary."""
        try:
            return json.loads(Config.AUTH_USERS_JSON)
        except json.JSONDecodeError:
            return {"admin": "$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewY5NU7qRVBQPnQm"}
    
    # Base / Aerodrome Configuration
    BASE_RPC_URL: str = os.getenv("BASE_RPC_URL", "https://mainnet.base.org")
    WALLET_PRIVATE_KEY: str = os.getenv("WALLET_PRIVATE_KEY", "")
    AERODROME_SUBGRAPH_URL: str = os.getenv("AERODROME_SUBGRAPH_URL", "https://api.thegraph.com/subgraphs/name/aerodrome-finance/aerodrome")
    AERODROME_ROUTER: str = os.getenv("AERODROME_ROUTER", "0x")
    AERODROME_POOL_ETH_BTC: str = os.getenv("AERODROME_POOL_ETH_BTC", "0x")
    
    # Hyperliquid Configuration
    HYPERLIQUID_API_KEY: str = os.getenv("HYPERLIQUID_API_KEY", "")
    HYPERLIQUID_API_SECRET: str = os.getenv("HYPERLIQUID_API_SECRET", "")
    HYPERLIQUID_BASE_URL: str = os.getenv("HYPERLIQUID_BASE_URL", "https://api.hyperliquid.xyz")
    
    # Strategy Parameters
    WATCH_INTERVAL_MIN: int = int(os.getenv("WATCH_INTERVAL_MIN", "10"))
    CRON_FULL_CHECK_HOURS: int = int(os.getenv("CRON_FULL_CHECK_HOURS", "12"))
    RANGE_TOTAL: float = float(os.getenv("RANGE_TOTAL", "0.30"))
    RECENTER_TRIGGER: float = float(os.getenv("RECENTER_TRIGGER", "0.01"))
    HYSTERESIS_REENTRY: float = float(os.getenv("HYSTERESIS_REENTRY", "0.002"))
    SLIPPAGE_BPS: int = int(os.getenv("SLIPPAGE_BPS", "20"))
    GAS_CAP_NATIVE: float = float(os.getenv("GAS_CAP_NATIVE", "0.01"))
    COOLDOWN_HOURS: int = int(os.getenv("COOLDOWN_HOURS", "2"))
    
    # Notification Settings (optional)
    TELEGRAM_BOT_TOKEN: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    TELEGRAM_CHAT_ID: str = os.getenv("TELEGRAM_CHAT_ID", "")
    DISCORD_WEBHOOK_URL: str = os.getenv("DISCORD_WEBHOOK_URL", "")
    EMAIL_SMTP_SERVER: str = os.getenv("EMAIL_SMTP_SERVER", "")
    EMAIL_SMTP_PORT: int = int(os.getenv("EMAIL_SMTP_PORT", "587"))
    EMAIL_FROM: str = os.getenv("EMAIL_FROM", "")
    EMAIL_TO: str = os.getenv("EMAIL_TO", "")
    EMAIL_PASSWORD: str = os.getenv("EMAIL_PASSWORD", "")
    
    @classmethod
    def validate(cls) -> bool:
        """Validate critical configuration parameters."""
        critical_params = [
            ("BASE_RPC_URL", cls.BASE_RPC_URL),
            ("WALLET_PRIVATE_KEY", cls.WALLET_PRIVATE_KEY),
            ("HYPERLIQUID_API_KEY", cls.HYPERLIQUID_API_KEY),
            ("HYPERLIQUID_API_SECRET", cls.HYPERLIQUID_API_SECRET),
        ]
        
        missing = [name for name, value in critical_params if not value or value == "0x"]
        
        if missing:
            print(f"⚠️  Warning: Missing critical configuration parameters: {', '.join(missing)}")
            return False
        
        return True
    
    @classmethod
    def to_dict(cls) -> Dict[str, Any]:
        """Export configuration as dictionary (excluding sensitive data)."""
        return {
            "app_env": cls.APP_ENV,
            "watch_interval_min": cls.WATCH_INTERVAL_MIN,
            "cron_full_check_hours": cls.CRON_FULL_CHECK_HOURS,
            "range_total": cls.RANGE_TOTAL,
            "recenter_trigger": cls.RECENTER_TRIGGER,
            "hysteresis_reentry": cls.HYSTERESIS_REENTRY,
            "slippage_bps": cls.SLIPPAGE_BPS,
            "gas_cap_native": cls.GAS_CAP_NATIVE,
            "cooldown_hours": cls.COOLDOWN_HOURS,
        }


# Singleton instance
config = Config()
