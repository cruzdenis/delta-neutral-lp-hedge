"""
Tick utilities - conversion between prices and ticks for Uniswap V3 style pools.
"""
import math


def price_to_tick(price: float, decimals_token0: int = 18, decimals_token1: int = 18) -> int:
    """
    Convert price to tick.
    
    Args:
        price: Price of token1 in terms of token0
        decimals_token0: Decimals of token0
        decimals_token1: Decimals of token1
    
    Returns:
        Tick value
    """
    # Adjust for decimals
    adjusted_price = price * (10 ** (decimals_token0 - decimals_token1))
    
    # Calculate tick: tick = floor(log_1.0001(price))
    tick = math.floor(math.log(adjusted_price, 1.0001))
    
    return tick


def tick_to_price(tick: int, decimals_token0: int = 18, decimals_token1: int = 18) -> float:
    """
    Convert tick to price.
    
    Args:
        tick: Tick value
        decimals_token0: Decimals of token0
        decimals_token1: Decimals of token1
    
    Returns:
        Price of token1 in terms of token0
    """
    # Calculate price: price = 1.0001^tick
    price = 1.0001 ** tick
    
    # Adjust for decimals
    adjusted_price = price / (10 ** (decimals_token0 - decimals_token1))
    
    return adjusted_price


def get_tick_spacing(fee_tier: int = 3000) -> int:
    """
    Get tick spacing for a given fee tier.
    
    Args:
        fee_tier: Fee tier in basis points (e.g., 3000 = 0.3%)
    
    Returns:
        Tick spacing
    """
    spacing_map = {
        100: 1,      # 0.01%
        500: 10,     # 0.05%
        3000: 60,    # 0.30%
        10000: 200   # 1.00%
    }
    
    return spacing_map.get(fee_tier, 60)


def round_tick_to_spacing(tick: int, spacing: int) -> int:
    """
    Round tick to nearest valid tick based on spacing.
    
    Args:
        tick: Raw tick value
        spacing: Tick spacing
    
    Returns:
        Rounded tick value
    """
    return round(tick / spacing) * spacing


def calculate_range_ticks(
    center_price: float,
    range_lower_pct: float,
    range_upper_pct: float,
    fee_tier: int = 3000,
    decimals_token0: int = 18,
    decimals_token1: int = 18
) -> tuple:
    """
    Calculate tick range from center price and range percentages.
    
    Args:
        center_price: Center price
        range_lower_pct: Lower range as percentage (e.g., 0.15 for -15%)
        range_upper_pct: Upper range as percentage (e.g., 0.15 for +15%)
        fee_tier: Fee tier in basis points
        decimals_token0: Decimals of token0
        decimals_token1: Decimals of token1
    
    Returns:
        Tuple of (tick_lower, tick_upper)
    """
    # Calculate price bounds
    price_lower = center_price * (1 - range_lower_pct)
    price_upper = center_price * (1 + range_upper_pct)
    
    # Convert to ticks
    tick_lower = price_to_tick(price_lower, decimals_token0, decimals_token1)
    tick_upper = price_to_tick(price_upper, decimals_token0, decimals_token1)
    
    # Round to tick spacing
    spacing = get_tick_spacing(fee_tier)
    tick_lower = round_tick_to_spacing(tick_lower, spacing)
    tick_upper = round_tick_to_spacing(tick_upper, spacing)
    
    return tick_lower, tick_upper
