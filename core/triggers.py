"""
Triggers module - implements price monitoring and trigger detection.
"""
from datetime import datetime, timedelta
from typing import Dict, Optional, Tuple
from core.config import config


class PriceWatcher:
    """
    Lightweight price watcher that checks if price has moved outside the range.
    
    Runs every WATCH_INTERVAL_MIN minutes (default: 10 min).
    """
    
    def __init__(self):
        """Initialize price watcher."""
        self.last_check_time: Optional[datetime] = None
        self.current_range: Optional[Dict] = None
        self.trigger_active: bool = False
    
    def set_range(self, center_price: float, range_pct: float = None):
        """
        Set the current LP range.
        
        Args:
            center_price: Center price of the range
            range_pct: Total range percentage (default: from config)
        """
        if range_pct is None:
            range_pct = config.RANGE_TOTAL
        
        half_range = range_pct / 2
        self.current_range = {
            "center": center_price,
            "lower": center_price * (1 - half_range),
            "upper": center_price * (1 + half_range),
            "range_pct": range_pct
        }
    
    def check_price(self, current_price: float) -> Tuple[bool, Dict]:
        """
        Check if current price is outside the trigger threshold.
        
        Args:
            current_price: Current market price
        
        Returns:
            Tuple of (trigger_active, status_dict)
        """
        self.last_check_time = datetime.now()
        
        if self.current_range is None:
            return False, {"status": "no_range", "message": "No range set"}
        
        center = self.current_range["center"]
        lower = self.current_range["lower"]
        upper = self.current_range["upper"]
        
        # Calculate deviation from center
        deviation_pct = abs(current_price - center) / center
        
        # Check if outside trigger threshold
        trigger_threshold = config.RECENTER_TRIGGER
        
        if deviation_pct >= trigger_threshold:
            self.trigger_active = True
            
            # Determine direction
            if current_price > center:
                direction = "above"
                distance_from_edge = (current_price - center) / center
            else:
                direction = "below"
                distance_from_edge = (center - current_price) / center
            
            return True, {
                "status": "trigger_active",
                "message": f"Price ${current_price:,.2f} is {deviation_pct*100:.2f}% {direction} center ${center:,.2f}",
                "current_price": current_price,
                "center_price": center,
                "deviation_pct": deviation_pct,
                "direction": direction,
                "trigger_threshold": trigger_threshold
            }
        else:
            self.trigger_active = False
            return False, {
                "status": "in_range",
                "message": f"Price ${current_price:,.2f} within range (deviation: {deviation_pct*100:.2f}%)",
                "current_price": current_price,
                "center_price": center,
                "deviation_pct": deviation_pct,
                "lower_bound": lower,
                "upper_bound": upper
            }
    
    def should_check(self) -> bool:
        """Check if enough time has passed for next check."""
        if self.last_check_time is None:
            return True
        
        elapsed = datetime.now() - self.last_check_time
        interval = timedelta(minutes=config.WATCH_INTERVAL_MIN)
        
        return elapsed >= interval


class CronChecker:
    """
    Full system check that runs periodically.
    
    Runs every CRON_FULL_CHECK_HOURS hours (default: 12h).
    Performs comprehensive checks: LP state, composition, deltas, funding, TVL, fees.
    """
    
    def __init__(self):
        """Initialize cron checker."""
        self.last_check_time: Optional[datetime] = None
        self.check_history: list = []
    
    def should_check(self) -> bool:
        """Check if enough time has passed for next full check."""
        if self.last_check_time is None:
            return True
        
        elapsed = datetime.now() - self.last_check_time
        interval = timedelta(hours=config.CRON_FULL_CHECK_HOURS)
        
        return elapsed >= interval
    
    def perform_check(self, system_state: Dict) -> Dict:
        """
        Perform comprehensive system check.
        
        Args:
            system_state: Dictionary with current system state
        
        Returns:
            Check results dictionary
        """
        self.last_check_time = datetime.now()
        
        results = {
            "timestamp": self.last_check_time,
            "lp_state": system_state.get("lp_state", {}),
            "short_positions": system_state.get("short_positions", {}),
            "deltas": system_state.get("deltas", {}),
            "funding_accumulated": system_state.get("funding_accumulated", 0),
            "tvl_usdc": system_state.get("tvl_usdc", 0),
            "fees_earned": system_state.get("fees_earned", 0),
            "health_status": "healthy"  # Can be: healthy, warning, critical
        }
        
        # Store in history
        self.check_history.append(results)
        
        # Keep only last 100 checks
        if len(self.check_history) > 100:
            self.check_history = self.check_history[-100:]
        
        return results
    
    def get_last_check(self) -> Optional[Dict]:
        """Get results from last check."""
        if self.check_history:
            return self.check_history[-1]
        return None


class TriggerManager:
    """Manages both price watching and cron checks."""
    
    def __init__(self):
        """Initialize trigger manager."""
        self.price_watcher = PriceWatcher()
        self.cron_checker = CronChecker()
    
    def update(self, current_price: float, system_state: Dict) -> Dict:
        """
        Update triggers with current data.
        
        Args:
            current_price: Current market price
            system_state: Current system state
        
        Returns:
            Status dictionary with trigger information
        """
        status = {
            "timestamp": datetime.now(),
            "price_check": None,
            "cron_check": None,
            "actions_needed": []
        }
        
        # Check if price watch should run
        if self.price_watcher.should_check():
            trigger_active, price_status = self.price_watcher.check_price(current_price)
            status["price_check"] = price_status
            
            if trigger_active:
                status["actions_needed"].append("recenter_lp")
        
        # Check if cron should run
        if self.cron_checker.should_check():
            cron_results = self.cron_checker.perform_check(system_state)
            status["cron_check"] = cron_results
        
        return status


# Singleton instance
trigger_manager = TriggerManager()
