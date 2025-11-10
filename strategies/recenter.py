"""
Recenter strategy - implements the core rebalancing logic.

Steps:
1. Remove 100% liquidity from current LP position
2. Calculate new range (±15%) centered on current price
3. Calculate target amounts for new range
4. Execute internal swap (ETH ↔ BTC) if needed
5. Mint new LP position
6. Equalize shorts (50% of each asset exposure)
"""
from typing import Dict, Tuple
from core.config import config
from core.safety import safety_manager
from integrations.aerodrome import aerodrome_client
from integrations.hyperliquid import hyperliquid_client
from utils.logs import app_logger


class RecenterStrategy:
    """
    Implements the recenter strategy for delta-neutral LP hedge.
    
    The strategy maintains:
    - LP position with ±15% range (30% total)
    - Short positions: 50% of BTC exposure + 50% of ETH exposure
    - Continuous hedge (don't close shorts on negative funding)
    """
    
    def __init__(self):
        """Initialize recenter strategy."""
        self.aerodrome = aerodrome_client
        self.hyperliquid = hyperliquid_client
    
    def assess_situation(self, position_id: str) -> Dict:
        """
        Assess current situation and determine if recenter is needed.
        
        Args:
            position_id: Current LP position ID
        
        Returns:
            Assessment dictionary
        """
        # Get current position
        position = self.aerodrome.get_position(position_id)
        
        # Get current market price (use average of BTC and ETH prices)
        btc_price = self.hyperliquid.get_mark_price("BTC/USDC")
        eth_price = self.hyperliquid.get_mark_price("ETH/USDC")
        
        # For ETH/BTC pair, the price is ETH in terms of BTC
        # Simplified: we'll use the ratio
        current_price = eth_price / btc_price if btc_price > 0 else 0.05
        
        # Calculate center from ticks (simplified)
        tick_lower = position.get('tick_lower', 0)
        tick_upper = position.get('tick_upper', 0)
        
        # Estimate center price (simplified, real implementation would use tick math)
        # For mock, we'll use a fixed center
        center_price = 0.05  # 1 ETH = 0.05 BTC (when BTC=$60k, ETH=$3k)
        
        # Calculate deviation
        deviation_pct = abs(current_price - center_price) / center_price if center_price > 0 else 0
        
        # Check if trigger threshold exceeded
        trigger_exceeded = deviation_pct >= config.RECENTER_TRIGGER
        
        assessment = {
            "position_id": position_id,
            "current_price": current_price,
            "center_price": center_price,
            "deviation_pct": deviation_pct,
            "trigger_threshold": config.RECENTER_TRIGGER,
            "trigger_exceeded": trigger_exceeded,
            "btc_price_usdc": btc_price,
            "eth_price_usdc": eth_price,
            "position": position
        }
        
        app_logger.info(
            "Situation assessed",
            deviation=f"{deviation_pct*100:.2f}%",
            trigger_exceeded=trigger_exceeded
        )
        
        return assessment
    
    def prepare_recenter_plan(self, assessment: Dict) -> Dict:
        """
        Prepare a detailed recenter plan with dry-run estimates.
        
        Args:
            assessment: Situation assessment
        
        Returns:
            Recenter plan dictionary
        """
        current_price = assessment['current_price']
        position_id = assessment['position_id']
        
        # Calculate new range
        half_range = config.RANGE_TOTAL / 2
        new_lower = current_price * (1 - half_range)
        new_upper = current_price * (1 + half_range)
        
        # Get current position balances (estimated)
        position = assessment['position']
        current_eth = position.get('token0_balance', 0)
        current_btc = position.get('token1_balance', 0)
        
        # Calculate target amounts for new range
        targets = self.aerodrome.calculate_target_amounts(
            new_lower,
            new_upper,
            {"ETH": current_eth, "BTC": current_btc}
        )
        
        # Estimate costs
        estimated_gas = 0.005  # Mock: ~$0.005 on Base L2
        estimated_slippage_bps = config.SLIPPAGE_BPS * 0.5  # Assume half of max
        
        # Get LP exposure for short calculation
        lp_exposure = self.aerodrome.get_lp_exposure(position_id)
        
        # Calculate target short sizes
        target_short_btc_usdc = 0.5 * lp_exposure['BTC_USDC']
        target_short_eth_usdc = 0.5 * lp_exposure['ETH_USDC']
        
        plan = {
            "new_range": {
                "lower": new_lower,
                "upper": new_upper,
                "center": current_price,
                "range_pct": config.RANGE_TOTAL
            },
            "targets": targets,
            "estimated_costs": {
                "gas_native": estimated_gas,
                "slippage_bps": estimated_slippage_bps,
                "total_cost_usdc": estimated_gas * 2000  # Assume ETH ~$2000
            },
            "short_targets": {
                "btc_usdc": target_short_btc_usdc,
                "eth_usdc": target_short_eth_usdc
            },
            "steps": [
                "1. Remove current LP position",
                "2. Calculate new range and targets",
                f"3. Swap {targets.get('swap_amount', 0):.4f} {targets.get('swap_from', 'N/A')} → {targets.get('swap_to', 'N/A')}" if targets.get('swap_needed') else "3. No swap needed",
                "4. Mint new LP position",
                "5. Equalize short positions"
            ]
        }
        
        app_logger.info("Recenter plan prepared", new_range=plan['new_range'])
        
        return plan
    
    def execute_recenter(
        self,
        position_id: str,
        dry_run: bool = False
    ) -> Dict:
        """
        Execute the recenter operation.
        
        Args:
            position_id: Current LP position ID
            dry_run: If True, simulate without executing
        
        Returns:
            Execution result dictionary
        """
        # Step 1: Assess situation
        assessment = self.assess_situation(position_id)
        
        # Step 2: Prepare plan
        plan = self.prepare_recenter_plan(assessment)
        
        if dry_run:
            app_logger.info("Dry-run mode: returning plan without execution")
            return {
                "success": True,
                "dry_run": True,
                "assessment": assessment,
                "plan": plan
            }
        
        # Step 3: Run safety checks
        safety_context = {
            "current_price": assessment['current_price'],
            "center_price": assessment['center_price'],
            "estimated_slippage_bps": plan['estimated_costs']['slippage_bps'],
            "max_slippage_bps": config.SLIPPAGE_BPS,
            "estimated_gas_native": plan['estimated_costs']['gas_native'],
            "max_gas_native": config.GAS_CAP_NATIVE,
            "pool_liquidity_usdc": self.aerodrome.get_pool_liquidity(),
            "min_liquidity_usdc": 10000,
            "aerodrome_healthy": self.aerodrome.health_check(),
            "hyperliquid_healthy": self.hyperliquid.health_check(),
            "cooldown_hours": config.COOLDOWN_HOURS
        }
        
        all_passed, safety_results = safety_manager.run_all_checks(safety_context)
        
        if not all_passed:
            app_logger.warning("Safety checks failed, aborting recenter")
            return {
                "success": False,
                "error": "Safety checks failed",
                "safety_results": safety_results,
                "plan": plan
            }
        
        # Step 4: Execute recenter
        try:
            results = {
                "success": True,
                "steps": [],
                "tx_hashes": []
            }
            
            # 4.1: Remove liquidity
            app_logger.info("Step 1: Removing liquidity")
            remove_result = self.aerodrome.remove_liquidity(position_id)
            results['steps'].append({"step": "remove_liquidity", "result": remove_result})
            if remove_result.get('tx_hash'):
                results['tx_hashes'].append(remove_result['tx_hash'])
            
            balances = remove_result.get('balances', {})
            
            # 4.2: Execute swap if needed
            if plan['targets'].get('swap_needed'):
                app_logger.info("Step 2: Executing swap")
                swap_result = self.aerodrome.swap(
                    from_token=plan['targets']['swap_from'],
                    to_token=plan['targets']['swap_to'],
                    amount=plan['targets']['swap_amount'],
                    slippage_bps=config.SLIPPAGE_BPS
                )
                results['steps'].append({"step": "swap", "result": swap_result})
                if swap_result.get('tx_hash'):
                    results['tx_hashes'].append(swap_result['tx_hash'])
                
                # Update balances
                balances = swap_result.get('new_balances', balances)
            
            # 4.3: Mint new position
            app_logger.info("Step 3: Minting new LP position")
            mint_result = self.aerodrome.mint_position(
                lower_price=plan['new_range']['lower'],
                upper_price=plan['new_range']['upper'],
                amount_eth=balances.get('ETH', 0),
                amount_btc=balances.get('BTC', 0),
                slippage_bps=config.SLIPPAGE_BPS
            )
            results['steps'].append({"step": "mint_position", "result": mint_result})
            if mint_result.get('tx_hash'):
                results['tx_hashes'].append(mint_result['tx_hash'])
            
            new_position_id = mint_result.get('position_id')
            
            # 4.4: Equalize shorts
            app_logger.info("Step 4: Equalizing short positions")
            short_results = self.equalize_shorts(new_position_id)
            results['steps'].append({"step": "equalize_shorts", "result": short_results})
            
            results['new_position_id'] = new_position_id
            results['new_range'] = plan['new_range']
            
            app_logger.info("Recenter executed successfully", new_position_id=new_position_id)
            
            return results
            
        except Exception as e:
            app_logger.error(f"Recenter execution failed: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def equalize_shorts(self, position_id: str) -> Dict:
        """
        Equalize short positions to match LP exposure.
        
        Args:
            position_id: LP position ID
        
        Returns:
            Equalization result dictionary
        """
        # Get LP exposure
        lp_exposure = self.aerodrome.get_lp_exposure(position_id)
        
        # Calculate target short sizes (50% of each asset exposure)
        target_btc_usdc = 0.5 * lp_exposure['BTC_USDC']
        target_eth_usdc = 0.5 * lp_exposure['ETH_USDC']
        
        # Adjust shorts
        btc_result = self.hyperliquid.adjust_short(
            symbol="BTC/USDC",
            target_size_usdc=target_btc_usdc,
            tolerance_pct=0.01  # 1% tolerance
        )
        
        eth_result = self.hyperliquid.adjust_short(
            symbol="ETH/USDC",
            target_size_usdc=target_eth_usdc,
            tolerance_pct=0.01
        )
        
        app_logger.info(
            "Shorts equalized",
            btc_target=target_btc_usdc,
            eth_target=target_eth_usdc
        )
        
        return {
            "success": True,
            "btc_short": btc_result,
            "eth_short": eth_result,
            "lp_exposure": lp_exposure
        }


# Singleton instance
recenter_strategy = RecenterStrategy()
