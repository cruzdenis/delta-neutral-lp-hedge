"""
Safety module - implements safety checks before executing rebalancing operations.
"""
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional
from core.config import config


class SafetyCheck:
    """Base class for safety checks."""
    
    def __init__(self, name: str):
        self.name = name
    
    def check(self, context: Dict) -> Tuple[bool, str]:
        """
        Perform the safety check.
        
        Args:
            context: Dictionary with relevant data for the check
        
        Returns:
            Tuple of (passed, message)
        """
        raise NotImplementedError


class HysteresisCheck(SafetyCheck):
    """
    Hysteresis check: ensure deviation is significant enough to warrant action.
    
    - Execute recenter only if deviation >= trigger threshold
    - Require re-entry > hysteresis threshold to avoid ping-pong
    """
    
    def __init__(self):
        super().__init__("Hysteresis Check")
        self.last_recenter_price: Optional[float] = None
    
    def check(self, context: Dict) -> Tuple[bool, str]:
        current_price = context.get('current_price', 0)
        center_price = context.get('center_price', 0)
        
        if center_price == 0:
            return False, "Center price is zero"
        
        # Calculate deviation percentage
        deviation = abs(current_price - center_price) / center_price
        
        # Check if deviation exceeds trigger threshold
        if deviation < config.RECENTER_TRIGGER:
            return False, f"Deviation {deviation*100:.2f}% < trigger {config.RECENTER_TRIGGER*100:.2f}%"
        
        # Check hysteresis: if we recently recentered, require larger movement
        if self.last_recenter_price is not None:
            price_change = abs(current_price - self.last_recenter_price) / self.last_recenter_price
            if price_change < config.HYSTERESIS_REENTRY:
                return False, f"Hysteresis: price change {price_change*100:.2f}% < required {config.HYSTERESIS_REENTRY*100:.2f}%"
        
        return True, f"Deviation {deviation*100:.2f}% exceeds trigger threshold"
    
    def record_recenter(self, price: float):
        """Record that a recenter occurred at this price."""
        self.last_recenter_price = price


class SlippageCheck(SafetyCheck):
    """Check that estimated slippage is within acceptable limits."""
    
    def __init__(self):
        super().__init__("Slippage Check")
    
    def check(self, context: Dict) -> Tuple[bool, str]:
        estimated_slippage_bps = context.get('estimated_slippage_bps', 0)
        max_slippage_bps = context.get('max_slippage_bps', config.SLIPPAGE_BPS)
        
        if estimated_slippage_bps > max_slippage_bps:
            return False, f"Slippage {estimated_slippage_bps} bps > max {max_slippage_bps} bps"
        
        return True, f"Slippage {estimated_slippage_bps} bps within limit"


class GasCheck(SafetyCheck):
    """Check that estimated gas cost is within acceptable limits."""
    
    def __init__(self):
        super().__init__("Gas Check")
    
    def check(self, context: Dict) -> Tuple[bool, str]:
        estimated_gas_native = context.get('estimated_gas_native', 0)
        max_gas_native = context.get('max_gas_native', config.GAS_CAP_NATIVE)
        
        if estimated_gas_native > max_gas_native:
            return False, f"Gas {estimated_gas_native:.4f} > max {max_gas_native:.4f}"
        
        return True, f"Gas {estimated_gas_native:.4f} within limit"


class LiquidityCheck(SafetyCheck):
    """Check that target pool/range has sufficient liquidity."""
    
    def __init__(self):
        super().__init__("Liquidity Check")
    
    def check(self, context: Dict) -> Tuple[bool, str]:
        pool_liquidity_usdc = context.get('pool_liquidity_usdc', 0)
        min_liquidity_usdc = context.get('min_liquidity_usdc', 10000)  # $10k minimum
        
        if pool_liquidity_usdc < min_liquidity_usdc:
            return False, f"Pool liquidity ${pool_liquidity_usdc:,.0f} < minimum ${min_liquidity_usdc:,.0f}"
        
        return True, f"Pool liquidity ${pool_liquidity_usdc:,.0f} sufficient"


class APIHealthCheck(SafetyCheck):
    """Check that required APIs are healthy and responsive."""
    
    def __init__(self):
        super().__init__("API Health Check")
    
    def check(self, context: Dict) -> Tuple[bool, str]:
        aerodrome_healthy = context.get('aerodrome_healthy', False)
        hyperliquid_healthy = context.get('hyperliquid_healthy', False)
        
        if not aerodrome_healthy:
            return False, "Aerodrome API is not healthy"
        
        if not hyperliquid_healthy:
            return False, "Hyperliquid API is not healthy"
        
        return True, "All APIs healthy"


class CooldownCheck(SafetyCheck):
    """Check that sufficient time has passed since last execution."""
    
    def __init__(self):
        super().__init__("Cooldown Check")
        self.last_execution_time: Optional[datetime] = None
    
    def check(self, context: Dict) -> Tuple[bool, str]:
        if self.last_execution_time is None:
            return True, "No previous execution"
        
        cooldown_hours = context.get('cooldown_hours', config.COOLDOWN_HOURS)
        elapsed = datetime.now() - self.last_execution_time
        required_cooldown = timedelta(hours=cooldown_hours)
        
        if elapsed < required_cooldown:
            remaining = required_cooldown - elapsed
            hours_remaining = remaining.total_seconds() / 3600
            return False, f"Cooldown: {hours_remaining:.1f}h remaining"
        
        return True, f"Cooldown satisfied ({elapsed.total_seconds()/3600:.1f}h since last execution)"
    
    def record_execution(self):
        """Record that an execution occurred."""
        self.last_execution_time = datetime.now()


class SafetyManager:
    """Manages all safety checks for the system."""
    
    def __init__(self):
        """Initialize safety manager with all checks."""
        self.checks: List[SafetyCheck] = [
            HysteresisCheck(),
            SlippageCheck(),
            GasCheck(),
            LiquidityCheck(),
            APIHealthCheck(),
            CooldownCheck()
        ]
    
    def run_all_checks(self, context: Dict) -> Tuple[bool, List[Dict[str, any]]]:
        """
        Run all safety checks.
        
        Args:
            context: Dictionary with data needed for checks
        
        Returns:
            Tuple of (all_passed, results_list)
            results_list contains dicts with {name, passed, message}
        """
        results = []
        all_passed = True
        
        for check in self.checks:
            passed, message = check.check(context)
            results.append({
                "name": check.name,
                "passed": passed,
                "message": message
            })
            
            if not passed:
                all_passed = False
        
        return all_passed, results
    
    def get_check(self, check_class) -> Optional[SafetyCheck]:
        """Get a specific check instance by class."""
        for check in self.checks:
            if isinstance(check, check_class):
                return check
        return None


# Singleton instance
safety_manager = SafetyManager()
