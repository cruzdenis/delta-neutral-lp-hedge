"""
Hyperliquid integration - handles perpetual short positions on Hyperliquid.

This is a mockable adapter interface. Real implementation would use:
- Hyperliquid REST API for positions and orders
- Hyperliquid WebSocket for real-time price feeds
"""
from typing import Dict, List, Optional
import requests
from datetime import datetime
from core.config import config
from utils.logs import app_logger


class HyperliquidClient:
    """
    Client for interacting with Hyperliquid perpetual exchange.
    
    Features:
    - Get mark prices
    - Query positions
    - Open/adjust short positions
    - Get funding rates
    """
    
    def __init__(self, mock_mode: bool = True):
        """
        Initialize Hyperliquid client.
        
        Args:
            mock_mode: If True, use mock data instead of real API calls
        """
        self.mock_mode = mock_mode
        self.base_url = config.HYPERLIQUID_BASE_URL
        self.api_key = config.HYPERLIQUID_API_KEY
        self.api_secret = config.HYPERLIQUID_API_SECRET
        
        if not mock_mode and (not self.api_key or not self.api_secret):
            app_logger.warning("Hyperliquid credentials not configured, using mock mode")
            self.mock_mode = True
        
        app_logger.info("Hyperliquid client initialized", mock_mode=self.mock_mode)
    
    def health_check(self) -> bool:
        """
        Check if Hyperliquid API is healthy.
        
        Returns:
            True if healthy, False otherwise
        """
        if self.mock_mode:
            return True
        
        try:
            # Simple health check: get mark price
            response = requests.get(f"{self.base_url}/info", timeout=5)
            if response.status_code == 200:
                app_logger.info("Hyperliquid health check OK")
                return True
        except Exception as e:
            app_logger.error(f"Hyperliquid health check failed: {e}")
        
        return False
    
    def get_mark_price(self, symbol: str) -> float:
        """
        Get current mark price for a symbol.
        
        Args:
            symbol: Trading pair symbol (e.g., "BTC/USDC", "ETH/USDC")
        
        Returns:
            Mark price
        """
        if self.mock_mode:
            # Mock prices
            mock_prices = {
                "BTC/USDC": 60000.0,
                "ETH/USDC": 3000.0
            }
            return mock_prices.get(symbol, 0.0)
        
        # Real implementation would call API
        # GET /info/mark_price?symbol=BTC-USDC
        
        return 0.0
    
    def get_funding_rate(self, symbol: str) -> Dict:
        """
        Get current and predicted funding rate.
        
        Args:
            symbol: Trading pair symbol
        
        Returns:
            Dictionary with current and predicted funding rates
        """
        if self.mock_mode:
            # Mock funding rates (annualized)
            return {
                "symbol": symbol,
                "current_rate": 0.0001,  # 0.01% per 8h = ~10.95% APR
                "predicted_rate": 0.00012,
                "next_funding_time": datetime.now().isoformat()
            }
        
        # Real implementation would call API
        # GET /info/funding?symbol=BTC-USDC
        
        return {}
    
    def get_position(self, symbol: str) -> Optional[Dict]:
        """
        Get current position for a symbol.
        
        Args:
            symbol: Trading pair symbol
        
        Returns:
            Position dictionary or None if no position
        """
        if self.mock_mode:
            # Mock position
            mock_positions = {
                "BTC/USDC": {
                    "symbol": "BTC/USDC",
                    "side": "short",
                    "size": 0.5,  # BTC
                    "entry_price": 59500.0,
                    "mark_price": 60000.0,
                    "liquidation_price": 75000.0,
                    "unrealized_pnl": -250.0,
                    "margin": 6000.0,
                    "leverage": 5.0
                },
                "ETH/USDC": {
                    "symbol": "ETH/USDC",
                    "side": "short",
                    "size": 10.0,  # ETH
                    "entry_price": 2950.0,
                    "mark_price": 3000.0,
                    "liquidation_price": 3750.0,
                    "unrealized_pnl": -500.0,
                    "margin": 6000.0,
                    "leverage": 5.0
                }
            }
            return mock_positions.get(symbol)
        
        # Real implementation would call API
        # GET /info/user_positions
        
        return None
    
    def get_all_positions(self) -> List[Dict]:
        """
        Get all open positions.
        
        Returns:
            List of position dictionaries
        """
        if self.mock_mode:
            btc_pos = self.get_position("BTC/USDC")
            eth_pos = self.get_position("ETH/USDC")
            return [p for p in [btc_pos, eth_pos] if p is not None]
        
        return []
    
    def calculate_position_size(
        self,
        target_size_usdc: float,
        mark_price: float,
        leverage: float = 1.0
    ) -> float:
        """
        Calculate position size in base currency.
        
        Args:
            target_size_usdc: Target position size in USDC
            mark_price: Current mark price
            leverage: Leverage to use (default: 1x for delta-neutral)
        
        Returns:
            Position size in base currency
        """
        # For delta-neutral, we use 1x leverage on the short side
        # Size = target_value / price
        return target_size_usdc / mark_price
    
    def adjust_short(
        self,
        symbol: str,
        target_size_usdc: float,
        tolerance_pct: float = 0.01
    ) -> Dict:
        """
        Adjust short position to target size.
        
        Args:
            symbol: Trading pair symbol
            target_size_usdc: Target position size in USDC
            tolerance_pct: Tolerance percentage (don't adjust if within tolerance)
        
        Returns:
            Adjustment result dictionary
        """
        mark_price = self.get_mark_price(symbol)
        target_size = self.calculate_position_size(target_size_usdc, mark_price)
        
        current_position = self.get_position(symbol)
        current_size = current_position['size'] if current_position else 0.0
        
        # Calculate difference
        size_diff = target_size - current_size
        diff_pct = abs(size_diff / target_size) if target_size > 0 else 0
        
        # Check if adjustment needed
        if diff_pct < tolerance_pct:
            app_logger.info(
                "Position within tolerance, no adjustment needed",
                symbol=symbol,
                current=current_size,
                target=target_size,
                diff_pct=diff_pct
            )
            return {
                "success": True,
                "adjusted": False,
                "message": "Position within tolerance",
                "current_size": current_size,
                "target_size": target_size
            }
        
        # Execute adjustment
        if self.mock_mode:
            app_logger.info(
                "Mock: Adjusting short position",
                symbol=symbol,
                from_size=current_size,
                to_size=target_size,
                diff=size_diff
            )
            
            return {
                "success": True,
                "adjusted": True,
                "symbol": symbol,
                "previous_size": current_size,
                "new_size": target_size,
                "size_diff": size_diff,
                "entry_price": mark_price,
                "order_id": f"mock_order_{symbol}_{int(datetime.now().timestamp())}"
            }
        
        # Real implementation would:
        # 1. Calculate order size (increase or decrease)
        # 2. Place market order via API
        # POST /exchange/order with appropriate params
        
        return {"success": False, "error": "Not implemented"}
    
    def close_position(self, symbol: str) -> Dict:
        """
        Close a position completely.
        
        Args:
            symbol: Trading pair symbol
        
        Returns:
            Close result dictionary
        """
        if self.mock_mode:
            app_logger.info("Mock: Closing position", symbol=symbol)
            return {
                "success": True,
                "symbol": symbol,
                "closed_size": 0.5,
                "realized_pnl": -250.0,
                "order_id": f"mock_close_{symbol}"
            }
        
        # Real implementation would place closing order
        return {"success": False, "error": "Not implemented"}
    
    def get_funding_history(
        self,
        symbol: str,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None
    ) -> List[Dict]:
        """
        Get funding rate history.
        
        Args:
            symbol: Trading pair symbol
            start_time: Start time (optional)
            end_time: End time (optional)
        
        Returns:
            List of funding rate records
        """
        if self.mock_mode:
            # Mock funding history
            return [
                {
                    "timestamp": datetime.now().isoformat(),
                    "symbol": symbol,
                    "funding_rate": 0.0001,
                    "payment": -0.05  # Negative = we pay (short position)
                }
            ]
        
        return []
    
    def calculate_total_funding_accrued(self) -> float:
        """
        Calculate total funding accrued across all positions.
        
        Returns:
            Total funding in USDC (negative = paid, positive = received)
        """
        if self.mock_mode:
            # Mock: shorts typically pay funding in bull markets
            return -125.50  # Paid $125.50 in funding
        
        return 0.0


# Singleton instance
hyperliquid_client = HyperliquidClient(mock_mode=True)
