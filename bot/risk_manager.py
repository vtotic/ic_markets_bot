from bot.logger import debug_logger

class RiskManager:
    def __init__(self, config):
        self.config = config
        self.risk_per_trade = config.get('risk_percent', 1.0) / 100.0
        self.max_daily_loss = config.get('max_daily_loss', 5.0) / 100.0

    def calculate_lot_size(self, balance, symbol_info, stop_loss_points):
        """Calculate lot size based on balance and SL distance"""
        if stop_loss_points <= 0:
            return 0.01
            
        risk_amount = balance * self.risk_per_trade
        
        # lot_size = risk_amount / (sl_points * point_value)
        # For simplicity in this logic (MT5 details variable per symbol)
        # We use a standard calculation pattern
        point = symbol_info.point
        if point == 0: return 0.01
        
        tick_value = symbol_info.trade_tick_value
        tick_size = symbol_info.trade_tick_size
        
        if tick_size == 0: return 0.01
        
        # risk_amount / (distance_in_ticks * tick_value)
        ticks = stop_loss_points / tick_size
        lot = risk_amount / (ticks * tick_value)
        
        # Round to step
        step = symbol_info.volume_step
        lot = round(lot / step) * step
        
        # Boundaries
        lot = max(symbol_info.volume_min, min(symbol_info.volume_max, lot))
        
        return round(lot, 2)

    def is_risk_ok(self, current_stats):
        """Check daily/weekly limits"""
        if current_stats['daily_loss_pct'] >= self.max_daily_loss:
            debug_logger.warning("Max daily loss reached. Stopping.")
            return False
            
        if current_stats['open_trades_count'] >= 5: # Max concurrent
            return False
            
        return True

    def get_dynamic_exit(self, price, side, atr):
        """Calculate initial SL and TP based on ATR"""
        sl_dist = atr * 2.0
        tp_dist = atr * 4.0 # 1:2 RR
        
        if side == "BUY":
            sl = price - sl_dist
            tp = price + tp_dist
        else:
            sl = price + sl_dist
            tp = price - tp_dist
            
        return sl, tp

    def check_break_even(self, current_price, position, atr):
        """
        Move SL to entry price if profit reaches 1 ATR
        Returns (True, new_sl) if it should be modified, (False, None) otherwise
        """
        if position is None:
            return False, None
            
        entry_price = position.price_open
        current_sl = position.sl
        side = "BUY" if position.type == 0 else "SELL"
        
        # Already at or better than BE?
        if side == "BUY" and current_sl >= entry_price:
            return False, None
        if side == "SELL" and current_sl > 0 and current_sl <= entry_price:
            return False, None
            
        profit_points = current_price - entry_price if side == "BUY" else entry_price - current_price
        
        if profit_points >= atr:
            return True, entry_price
            
        return False, None

    def check_trailing_stop(self, current_price, position, atr):
        """
        Calculates a trailing stop distance of 1.5 ATR.
        Returns (True, new_sl) if SL should be tightened, (False, None) otherwise.
        """
        if position is None:
            return False, None
            
        current_sl = position.sl
        side = "BUY" if position.type == 0 else "SELL"
        trail_dist = atr * 1.5
        
        if side == "BUY":
            proposed_sl = current_price - trail_dist
            if current_sl == 0 or proposed_sl > current_sl:
                return True, round(proposed_sl, 5)
        else:
            proposed_sl = current_price + trail_dist
            if current_sl == 0 or proposed_sl < current_sl:
                return True, round(proposed_sl, 5)
                
        return False, None
