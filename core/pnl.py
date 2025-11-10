"""
PnL (Profit and Loss) module - consolidates PnL from LP positions and shorts.
Tracks attribution by protocol (Aerodrome vs Hyperliquid).
"""
from datetime import datetime
from typing import Dict, List, Optional
import pandas as pd


class PnLTracker:
    """
    Tracks profit and loss across different protocols.
    
    Protocols:
    - Aerodrome_LP: LP position fees and IL
    - Hyperliquid_Short_BTC: Short position on BTC/USDC
    - Hyperliquid_Short_ETH: Short position on ETH/USDC
    """
    
    def __init__(self):
        """Initialize PnL tracker."""
        self.pnl_history: List[Dict] = []
    
    def record_pnl(
        self,
        protocol: str,
        pnl_usdc: float,
        timestamp: datetime = None,
        details: Optional[Dict] = None
    ):
        """
        Record PnL for a specific protocol.
        
        Args:
            protocol: Protocol name (e.g., "Aerodrome_LP", "Hyperliquid_Short_BTC")
            pnl_usdc: PnL amount in USDC
            timestamp: Timestamp of the PnL (default: now)
            details: Optional additional details
        """
        if timestamp is None:
            timestamp = datetime.now()
        
        record = {
            "timestamp": timestamp,
            "protocol": protocol,
            "pnl_usdc": pnl_usdc,
            "details": details or {}
        }
        
        self.pnl_history.append(record)
    
    def get_total_pnl(self, protocol: Optional[str] = None) -> float:
        """
        Get total PnL, optionally filtered by protocol.
        
        Args:
            protocol: Optional protocol filter
        
        Returns:
            Total PnL in USDC
        """
        if protocol:
            filtered = [r for r in self.pnl_history if r['protocol'] == protocol]
        else:
            filtered = self.pnl_history
        
        return sum(r['pnl_usdc'] for r in filtered)
    
    def get_pnl_by_protocol(self) -> Dict[str, float]:
        """
        Get PnL breakdown by protocol.
        
        Returns:
            Dictionary mapping protocol to total PnL
        """
        protocols = set(r['protocol'] for r in self.pnl_history)
        return {
            protocol: self.get_total_pnl(protocol)
            for protocol in protocols
        }
    
    def get_history_df(self) -> pd.DataFrame:
        """Get PnL history as a pandas DataFrame."""
        if not self.pnl_history:
            return pd.DataFrame(columns=["timestamp", "protocol", "pnl_usdc", "details"])
        
        df = pd.DataFrame(self.pnl_history)
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        return df
    
    def get_daily_pnl(self) -> pd.DataFrame:
        """
        Get daily aggregated PnL by protocol.
        
        Returns:
            DataFrame with columns: date, protocol, pnl_usdc
        """
        df = self.get_history_df()
        if df.empty:
            return pd.DataFrame(columns=["date", "protocol", "pnl_usdc"])
        
        df['date'] = df['timestamp'].dt.date
        daily = df.groupby(['date', 'protocol'])['pnl_usdc'].sum().reset_index()
        return daily
    
    def get_cumulative_pnl(self) -> pd.DataFrame:
        """
        Get cumulative PnL over time by protocol.
        
        Returns:
            DataFrame with columns: timestamp, protocol, cumulative_pnl
        """
        df = self.get_history_df()
        if df.empty:
            return pd.DataFrame(columns=["timestamp", "protocol", "cumulative_pnl"])
        
        df = df.sort_values('timestamp')
        df['cumulative_pnl'] = df.groupby('protocol')['pnl_usdc'].cumsum()
        return df[['timestamp', 'protocol', 'cumulative_pnl']]
    
    def export_to_csv(self, filepath: str):
        """Export PnL history to CSV file."""
        df = self.get_history_df()
        # Convert details dict to JSON string for CSV export
        df['details'] = df['details'].apply(str)
        df.to_csv(filepath, index=False)
    
    def import_from_csv(self, filepath: str):
        """Import PnL history from CSV file."""
        df = pd.read_csv(filepath)
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        
        # Convert details back to dict (simple eval, be careful with untrusted data)
        import ast
        df['details'] = df['details'].apply(lambda x: ast.literal_eval(x) if pd.notna(x) else {})
        
        self.pnl_history = df.to_dict('records')
    
    def calculate_attribution(self) -> Dict[str, Dict[str, float]]:
        """
        Calculate PnL attribution statistics.
        
        Returns:
            Dictionary with attribution metrics by protocol
        """
        by_protocol = self.get_pnl_by_protocol()
        total_pnl = sum(by_protocol.values())
        
        attribution = {}
        for protocol, pnl in by_protocol.items():
            attribution[protocol] = {
                "total_pnl": pnl,
                "percentage": (pnl / total_pnl * 100) if total_pnl != 0 else 0.0
            }
        
        return attribution


# Singleton instance
pnl_tracker = PnLTracker()
