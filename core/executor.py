"""
Executor module - orchestrates the execution of rebalancing operations.
"""
from typing import Dict, Optional, Tuple
from datetime import datetime
from core.safety import safety_manager, HysteresisCheck, CooldownCheck
from core.config import config


class ExecutionMode:
    """Execution mode constants."""
    MANUAL = "manual"
    AUTO = "auto"
    DRY_RUN = "dry_run"


class ExecutionResult:
    """Result of an execution operation."""
    
    def __init__(
        self,
        success: bool,
        message: str,
        details: Optional[Dict] = None,
        tx_hashes: Optional[list] = None
    ):
        self.success = success
        self.message = message
        self.details = details or {}
        self.tx_hashes = tx_hashes or []
        self.timestamp = datetime.now()
    
    def to_dict(self) -> Dict:
        """Convert to dictionary."""
        return {
            "success": self.success,
            "message": self.message,
            "details": self.details,
            "tx_hashes": self.tx_hashes,
            "timestamp": self.timestamp
        }


class Executor:
    """
    Orchestrates execution of rebalancing operations.
    
    Modes:
    - Manual (default): Show dry-run, wait for user confirmation
    - Auto: Execute automatically if all safety checks pass
    - Dry-run: Simulate without executing
    """
    
    def __init__(self):
        """Initialize executor."""
        self.execution_history: list = []
        self.mode = ExecutionMode.MANUAL
    
    def set_mode(self, mode: str):
        """Set execution mode."""
        if mode not in [ExecutionMode.MANUAL, ExecutionMode.AUTO, ExecutionMode.DRY_RUN]:
            raise ValueError(f"Invalid mode: {mode}")
        self.mode = mode
    
    def prepare_recenter(self, context: Dict) -> Tuple[bool, Dict]:
        """
        Prepare recenter operation with dry-run simulation.
        
        Args:
            context: Context with current state and parameters
        
        Returns:
            Tuple of (can_proceed, preparation_results)
        """
        # Run safety checks
        all_passed, safety_results = safety_manager.run_all_checks(context)
        
        # Calculate proposed changes
        current_price = context.get('current_price', 0)
        center_price = context.get('center_price', 0)
        
        # New range calculation
        half_range = config.RANGE_TOTAL / 2
        new_lower = current_price * (1 - half_range)
        new_upper = current_price * (1 + half_range)
        
        preparation = {
            "safety_checks": safety_results,
            "all_checks_passed": all_passed,
            "proposed_range": {
                "center": current_price,
                "lower": new_lower,
                "upper": new_upper,
                "range_pct": config.RANGE_TOTAL
            },
            "current_state": {
                "center": center_price,
                "current_price": current_price,
                "deviation_pct": abs(current_price - center_price) / center_price if center_price > 0 else 0
            },
            "estimated_costs": context.get('estimated_costs', {}),
            "can_proceed": all_passed
        }
        
        return all_passed, preparation
    
    def execute_recenter(
        self,
        aerodrome_client,
        hyperliquid_client,
        context: Dict,
        force: bool = False
    ) -> ExecutionResult:
        """
        Execute recenter operation.
        
        Args:
            aerodrome_client: Aerodrome integration client
            hyperliquid_client: Hyperliquid integration client
            context: Execution context
            force: Force execution even if safety checks fail (use with caution)
        
        Returns:
            ExecutionResult
        """
        # Dry-run mode
        if self.mode == ExecutionMode.DRY_RUN:
            can_proceed, prep = self.prepare_recenter(context)
            return ExecutionResult(
                success=True,
                message="Dry-run completed (no actual execution)",
                details=prep
            )
        
        # Check safety
        if not force:
            can_proceed, prep = self.prepare_recenter(context)
            if not can_proceed:
                return ExecutionResult(
                    success=False,
                    message="Safety checks failed",
                    details=prep
                )
        
        # Auto mode: proceed automatically
        # Manual mode: should have been confirmed by user before calling this
        
        try:
            tx_hashes = []
            
            # Step 1: Remove old LP position
            remove_result = aerodrome_client.remove_liquidity(context.get('position_id'))
            if not remove_result['success']:
                return ExecutionResult(
                    success=False,
                    message="Failed to remove liquidity",
                    details=remove_result
                )
            tx_hashes.append(remove_result.get('tx_hash'))
            
            balances = remove_result['balances']
            
            # Step 2: Calculate new range and targets
            current_price = context.get('current_price')
            half_range = config.RANGE_TOTAL / 2
            new_lower = current_price * (1 - half_range)
            new_upper = current_price * (1 + half_range)
            
            # Step 3: Get target amounts for new range
            targets = aerodrome_client.calculate_target_amounts(
                new_lower,
                new_upper,
                balances
            )
            
            # Step 4: Execute swap if needed
            if targets['swap_needed']:
                swap_result = aerodrome_client.swap(
                    from_token=targets['swap_from'],
                    to_token=targets['swap_to'],
                    amount=targets['swap_amount'],
                    slippage_bps=config.SLIPPAGE_BPS
                )
                if not swap_result['success']:
                    return ExecutionResult(
                        success=False,
                        message="Swap failed",
                        details=swap_result
                    )
                tx_hashes.append(swap_result.get('tx_hash'))
                balances = swap_result['new_balances']
            
            # Step 5: Mint new LP position
            mint_result = aerodrome_client.mint_position(
                lower_price=new_lower,
                upper_price=new_upper,
                amount_eth=balances['ETH'],
                amount_btc=balances['BTC'],
                slippage_bps=config.SLIPPAGE_BPS
            )
            if not mint_result['success']:
                return ExecutionResult(
                    success=False,
                    message="Mint failed",
                    details=mint_result
                )
            tx_hashes.append(mint_result.get('tx_hash'))
            
            new_position_id = mint_result['position_id']
            
            # Step 6: Equalize shorts
            lp_exposure = aerodrome_client.get_lp_exposure(new_position_id)
            
            # Adjust shorts: 50% of each asset exposure
            short_btc_result = hyperliquid_client.adjust_short(
                symbol="BTC/USDC",
                target_size_usdc=0.5 * lp_exposure['BTC_USDC'],
                tolerance_pct=0.01
            )
            
            short_eth_result = hyperliquid_client.adjust_short(
                symbol="ETH/USDC",
                target_size_usdc=0.5 * lp_exposure['ETH_USDC'],
                tolerance_pct=0.01
            )
            
            # Record execution
            hysteresis_check = safety_manager.get_check(HysteresisCheck)
            if hysteresis_check:
                hysteresis_check.record_recenter(current_price)
            
            cooldown_check = safety_manager.get_check(CooldownCheck)
            if cooldown_check:
                cooldown_check.record_execution()
            
            result = ExecutionResult(
                success=True,
                message="Recenter executed successfully",
                details={
                    "new_position_id": new_position_id,
                    "new_range": {"lower": new_lower, "upper": new_upper},
                    "shorts": {
                        "BTC": short_btc_result,
                        "ETH": short_eth_result
                    }
                },
                tx_hashes=tx_hashes
            )
            
            self.execution_history.append(result.to_dict())
            return result
            
        except Exception as e:
            return ExecutionResult(
                success=False,
                message=f"Execution failed: {str(e)}",
                details={"error": str(e)}
            )
    
    def execute_equalize_shorts_only(
        self,
        aerodrome_client,
        hyperliquid_client,
        position_id: str
    ) -> ExecutionResult:
        """
        Execute only short equalization without touching LP.
        
        Args:
            aerodrome_client: Aerodrome integration client
            hyperliquid_client: Hyperliquid integration client
            position_id: Current LP position ID
        
        Returns:
            ExecutionResult
        """
        try:
            # Get current LP exposure
            lp_exposure = aerodrome_client.get_lp_exposure(position_id)
            
            # Adjust shorts
            short_btc_result = hyperliquid_client.adjust_short(
                symbol="BTC/USDC",
                target_size_usdc=0.5 * lp_exposure['BTC_USDC'],
                tolerance_pct=0.01
            )
            
            short_eth_result = hyperliquid_client.adjust_short(
                symbol="ETH/USDC",
                target_size_usdc=0.5 * lp_exposure['ETH_USDC'],
                tolerance_pct=0.01
            )
            
            result = ExecutionResult(
                success=True,
                message="Shorts equalized successfully",
                details={
                    "BTC": short_btc_result,
                    "ETH": short_eth_result
                }
            )
            
            self.execution_history.append(result.to_dict())
            return result
            
        except Exception as e:
            return ExecutionResult(
                success=False,
                message=f"Equalization failed: {str(e)}",
                details={"error": str(e)}
            )


# Singleton instance
executor = Executor()
