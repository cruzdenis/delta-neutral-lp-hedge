"""
NAV (Net Asset Value) module - implements unit accounting with quota starting at 1.00.
Handles cash flows (in/out) without distorting returns.
"""
from datetime import datetime
from typing import Dict, List, Tuple
import pandas as pd


class UnitAccounting:
    """
    Implements unit accounting for the fund.
    
    Formula:
    - NAV_t = NAV_{t-1} + ΣPnL_t - fees_t
    - Units_t = Units_{t-1} + In_t/Price_{t-1} - Out_t/Price_{t-1}
    - Price_t = NAV_t / Units_t
    
    Initial state: NAV = 1.00, Units = 1.00, Price = 1.00
    """
    
    def __init__(self, initial_nav: float = 1.0, initial_units: float = 1.0):
        """
        Initialize unit accounting.
        
        Args:
            initial_nav: Initial NAV in USDC (default 1.0)
            initial_units: Initial number of units (default 1.0)
        """
        self.history: List[Dict] = []
        self.current_nav = initial_nav
        self.current_units = initial_units
        self.current_price = initial_nav / initial_units if initial_units > 0 else 1.0
        
        # Record initial state
        self._record_state(
            timestamp=datetime.now(),
            pnl=0.0,
            fees=0.0,
            cash_in=0.0,
            cash_out=0.0,
            memo="Initial state"
        )
    
    def _record_state(
        self,
        timestamp: datetime,
        pnl: float,
        fees: float,
        cash_in: float,
        cash_out: float,
        memo: str = ""
    ):
        """Record current state to history."""
        self.history.append({
            "timestamp": timestamp,
            "nav": self.current_nav,
            "units": self.current_units,
            "price": self.current_price,
            "pnl": pnl,
            "fees": fees,
            "cash_in": cash_in,
            "cash_out": cash_out,
            "memo": memo
        })
    
    def update(
        self,
        pnl: float = 0.0,
        fees: float = 0.0,
        cash_in: float = 0.0,
        cash_out: float = 0.0,
        timestamp: datetime = None,
        memo: str = ""
    ) -> Tuple[float, float, float]:
        """
        Update NAV with PnL, fees, and cash flows.
        
        Args:
            pnl: Profit/Loss for the period (in USDC)
            fees: Fees paid during the period (in USDC)
            cash_in: Cash deposited (in USDC)
            cash_out: Cash withdrawn (in USDC)
            timestamp: Timestamp of the update (default: now)
            memo: Optional memo for this update
        
        Returns:
            Tuple of (new_nav, new_units, new_price)
        """
        if timestamp is None:
            timestamp = datetime.now()
        
        # Store previous price for unit calculations
        prev_price = self.current_price
        
        # Update NAV: NAV_t = NAV_{t-1} + PnL - fees
        self.current_nav = self.current_nav + pnl - fees
        
        # Update Units based on cash flows
        # Units_t = Units_{t-1} + In_t/Price_{t-1} - Out_t/Price_{t-1}
        if prev_price > 0:
            units_from_cash_in = cash_in / prev_price
            units_from_cash_out = cash_out / prev_price
            self.current_units = self.current_units + units_from_cash_in - units_from_cash_out
        
        # Update Price: Price_t = NAV_t / Units_t
        if self.current_units > 0:
            self.current_price = self.current_nav / self.current_units
        else:
            self.current_price = 1.0
        
        # Record state
        self._record_state(
            timestamp=timestamp,
            pnl=pnl,
            fees=fees,
            cash_in=cash_in,
            cash_out=cash_out,
            memo=memo
        )
        
        return self.current_nav, self.current_units, self.current_price
    
    def get_current_state(self) -> Dict[str, float]:
        """Get current NAV, units, and price."""
        return {
            "nav": self.current_nav,
            "units": self.current_units,
            "price": self.current_price
        }
    
    def get_history_df(self) -> pd.DataFrame:
        """Get history as a pandas DataFrame."""
        return pd.DataFrame(self.history)
    
    def calculate_returns(self) -> Dict[str, float]:
        """
        Calculate various return metrics.
        
        Returns:
            Dictionary with MTD, YTD, and total returns
        """
        if len(self.history) < 2:
            return {"mtd": 0.0, "ytd": 0.0, "total": 0.0, "inception": 0.0}
        
        df = self.get_history_df()
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        
        current_price = self.current_price
        initial_price = df.iloc[0]['price']
        
        # Total return since inception
        total_return = (current_price / initial_price - 1.0) * 100 if initial_price > 0 else 0.0
        
        # MTD (Month-to-Date)
        now = datetime.now()
        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        mtd_data = df[df['timestamp'] >= month_start]
        if len(mtd_data) > 0:
            mtd_start_price = mtd_data.iloc[0]['price']
            mtd_return = (current_price / mtd_start_price - 1.0) * 100 if mtd_start_price > 0 else 0.0
        else:
            mtd_return = 0.0
        
        # YTD (Year-to-Date)
        year_start = now.replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0)
        ytd_data = df[df['timestamp'] >= year_start]
        if len(ytd_data) > 0:
            ytd_start_price = ytd_data.iloc[0]['price']
            ytd_return = (current_price / ytd_start_price - 1.0) * 100 if ytd_start_price > 0 else 0.0
        else:
            ytd_return = 0.0
        
        return {
            "mtd": mtd_return,
            "ytd": ytd_return,
            "total": total_return,
            "inception": total_return  # Same as total for now
        }
    
    def export_to_csv(self, filepath: str):
        """Export history to CSV file."""
        df = self.get_history_df()
        df.to_csv(filepath, index=False)
    
    def import_from_csv(self, filepath: str):
        """Import history from CSV file."""
        df = pd.read_csv(filepath)
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        
        # Restore state from last row
        if len(df) > 0:
            last_row = df.iloc[-1]
            self.current_nav = last_row['nav']
            self.current_units = last_row['units']
            self.current_price = last_row['price']
            self.history = df.to_dict('records')


# Singleton instance
unit_accounting = UnitAccounting()
