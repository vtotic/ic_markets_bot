import asyncio
import threading
import time
from bot.trader import MT5Trader
from bot.strategy import TradingStrategy
from bot.risk_manager import RiskManager
from bot.ml_model import MLModel
from bot.forecasting_model import ForecastingModel
from bot.telegram_notifier import TelegramNotifier
from bot.pyramiding_manager import PyramidingManager
from bot.logger import debug_logger, trade_logger
from menu import BotMenu
import yaml

class ICBot:
    def __init__(self, config):
        self.config = config
        self.trader = MT5Trader(config)
        self.strategy = TradingStrategy(config)
        self.risk_manager = RiskManager(config)
        self.ml_model = MLModel()
        self.forecast_model = ForecastingModel()
        self.notifier = TelegramNotifier(config['telegram_token'], config['telegram_chat_id'])
        self.pyramid_manager = PyramidingManager(config)
        self.running = False

    async def run_symbol(self, symbol):
        debug_logger.info(f"Starting bot for {symbol}")
        while self.running:
            try:
                # 1. Get Data
                dfs = {
                    '1m': self.trader.get_data(symbol, 'M1'),
                    '5m': self.trader.get_data(symbol, 'M5'),
                    '15m': self.trader.get_data(symbol, 'M15')
                }
                
                if any(df.empty for df in dfs.values()):
                    await asyncio.sleep(10)
                    continue

                # 3. Apply Strategy
                for tf in dfs:
                    dfs[tf] = self.strategy.calculate_indicators(dfs[tf])
                
                signal = self.strategy.analyze(dfs)
                
                # 4. ML / Forecast Filters
                if signal:
                    ml_prob = self.ml_model.predict_proba(dfs['1m'])
                    forecast_prob = self.forecast_model.predict_direction(dfs['1m'])
                    
                    if ml_prob >= 0.65 and forecast_prob >= 0.60:
                        # Open Trade
                        balance = 10000 # Mock account balance, should get from MT5
                        info = self.trader.get_data(symbol, 'M1', 1) # Get sym info... simplified
                        # In real use, we need mt5.symbol_info(symbol)
                        
                        atr = dfs['1m'].iloc[-1]['atr']
                        sl, tp = self.risk_manager.get_dynamic_exit(dfs['1m'].iloc[-1]['close'], signal, atr)
                        
                        # Simplified position size for demo
                        lot = 0.1 
                        
                        res = self.trader.open_trade(symbol, signal, lot, sl, tp, comment="ML Scalper")
                        if res:
                            self.notifier.notify_trade_open(symbol, signal, lot, dfs['1m'].iloc[-1]['close'], sl, tp, ml_prob*100, forecast_prob*100)
                
                # 5. Risk Management Loop (Trailing Stop / Break-Even)
                # This should run more frequently than candle close, but for simplicity
                # in this architecture we'll check it here. For tick-level, a separate
                # async task per symbol is better.
                positions = self.trader.get_positions(symbol)
                if positions:
                    current_price = self.trader.get_data(symbol, 'M1', 1).iloc[-1]['close']
                    current_atr = dfs['1m'].iloc[-1]['atr']
                    for pos in positions:
                        # Break Even
                        should_be, new_sl = self.risk_manager.check_break_even(current_price, pos, current_atr)
                        if should_be:
                            if self.trader.modify_position(pos.ticket, symbol, new_sl):
                                self.notifier.send_message(f"🛡 *Break-Even Activated* for `{symbol}`")
                                debug_logger.info(f"Break Even set for {symbol} ticket {pos.ticket}")
                                continue # Don't conflict with trailing stop right away
                                
                        # Trailing Stop
                        should_trail, new_sl = self.risk_manager.check_trailing_stop(current_price, pos, current_atr)
                        if should_trail:
                            if self.trader.modify_position(pos.ticket, symbol, new_sl):
                                debug_logger.info(f"Trailing Stop moved for {symbol} ticket {pos.ticket}")
                
                # 6. Check Pyramiding for open positions
                if self.config.get('pyramiding', True) and positions:
                    # We already have current_price and current_atr from step 5
                    ml_prob = self.ml_model.predict_proba(dfs['1m'])
                    forecast_prob = self.forecast_model.predict_direction(dfs['1m'])
                    base_lot = 0.1 # Should be from risk_manager.calculate_lot_size, using 0.1 for demo
                    
                    do_scale, new_lot = self.pyramid_manager.should_scale_in(
                        positions, current_price, current_atr, ml_prob, forecast_prob, base_lot)
                        
                    if do_scale:
                        side = "BUY" if positions[0].type == 0 else "SELL"
                        new_sl = self.pyramid_manager.calculate_new_sl(positions, side, current_atr)
                        
                        res = self.trader.open_trade(symbol, side, new_lot, new_sl, None, comment="Pyramid")
                        if res:
                            self.notifier.send_message(f"🔼 *Pyramiding*: Added {new_lot} to `{symbol}`")
                            debug_logger.info(f"Scaled in {symbol} with {new_lot} lots")
                
                await asyncio.sleep(60) # Wait for next candle
            except Exception as e:
                debug_logger.error(f"Error in {symbol} loop: {e}")
                await asyncio.sleep(10)

    async def main(self):
        if not self.trader.connect():
            return
            
        self.running = True
        symbols = self.config.get('symbols', [])
        tasks = [self.run_symbol(s) for s in symbols]
        await asyncio.gather(*tasks)

if __name__ == "__main__":
    menu = BotMenu()
    menu.load_config('config/config.yaml')
    result = menu.display()
    
    if isinstance(result, dict) and result.get("action") == "START":
        # Override config symbols with user selection
        menu.config['symbols'] = result.get("symbols", menu.config.get('symbols', []))
        bot = ICBot(menu.config)
        asyncio.run(bot.main())
