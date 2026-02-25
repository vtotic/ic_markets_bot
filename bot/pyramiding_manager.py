from bot.logger import debug_logger

class PyramidingManager:
    def __init__(self, config):
        self.config = config
        self.scaling_factors = [1.0, 0.7, 0.5, 0.3] # Decreasing sizes

    def should_scale_in(self, positions, current_price, atr, ml_prob, forecast_prob, base_lot_size):
        """
        Check if we should add another position.
        Conditions:
        - The most recent position is in profit by at least 1 ATR
        - ML and Forecast still favorable (> 60%)
        - Current pyramid level < 4
        """
        if not positions:
            return False, 0.0
            
        level = len(positions)
        if level >= len(self.scaling_factors):
            return False, 0.0
            
        # Get the worst price to calculate profit (since it's a trend following scale-in)
        # Actually, we scale in if the *last* position is in profit.
        # Assuming positions are sorted by time (MT5 usually returns them that way)
        # We can also just check the average profit or the profit of the last added position.
        # Let's check the position that is closest to current price (last added).
        position_type = positions[0].type
        
        if position_type == 0: # BUY
            # Find the highest entry price (the last one added in a rising trend)
            last_entry = max([p.price_open for p in positions])
            profit_points = current_price - last_entry
        else: # SELL
            # Find the lowest entry price (the last one added in a falling trend)
            last_entry = min([p.price_open for p in positions])
            profit_points = last_entry - current_price
            
        if profit_points >= atr and ml_prob >= 0.6 and forecast_prob >= 0.6:
            new_lot = base_lot_size * self.scaling_factors[level]
            # Rounding to 2 decimals for MT5 standard lots
            new_lot = round(new_lot, 2)
            if new_lot > 0:
                return True, new_lot
            
        return False, 0.0

    def calculate_new_sl(self, positions, side, atr):
        """Recalculate global SL for all positions to lock profit"""
        # Move SL to break-even or trail
        if not positions:
            return None
            
        prices = [p.price_open for p in positions]
        avg_price = sum(prices) / len(prices)
        
        if side == "BUY":
            new_sl = avg_price + (atr * 0.5) # Slight profit lock
        else:
            new_sl = avg_price - (atr * 0.5)
            
        return new_sl
