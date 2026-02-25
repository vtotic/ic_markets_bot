import pandas as pd
import numpy as np
from datetime import timedelta
from bot.logger import debug_logger
from bot.strategy import TradingStrategy
from bot.risk_manager import RiskManager
from bot.ml_model import MLModel
from bot.forecasting_model import ForecastingModel
from tabulate import tabulate

class TradeSim:
    def __init__(self, ticket, type_str, entry_time, entry_price, sl, tp, lots):
        self.ticket = ticket
        self.type_str = type_str # "BUY" or "SELL"
        self.entry_time = entry_time
        self.entry_price = entry_price
        self.sl = sl
        self.tp = tp
        self.lots = lots
        self.status = "OPEN"
        self.exit_price = None
        self.exit_time = None
        self.pnl = 0.0

class Backtester:
    def __init__(self, config):
        self.config = config
        self.initial_balance = config.get('balance', 10000.0)
        self.balance = self.initial_balance
        self.strategy = TradingStrategy()
        self.risk_manager = RiskManager(config)
        self.ml_model = MLModel()
        self.forecast_model = ForecastingModel()
        
        self.trades = []
        self.open_trades = []
        self.ticket_counter = 1

    def calculate_atr(self, df):
        import pandas_ta as ta
        return ta.atr(df['high'], df['low'], df['close'], length=14)

    def run(self, df):
        """Run backtest on a loaded DataFrame of historical 1M or 5M data."""
        debug_logger.info("Initializing Backtester engine...")
        
        if len(df) < 50:
            print("Not enough data to backtest.")
            return

        # Precalculate standard strategy features to speed up loops
        df = self.strategy.calculate_indicators(df)
        df['atr_real'] = self.calculate_atr(df) # For risk calculations
        df = df.dropna().reset_index(drop=True)
        
        use_ml = self.config.get('ml_enabled', True)
        use_forecast = self.config.get('forecast_enabled', True)
        ml_thresh = self.config.get('ml_threshold', 0.65)
        forecast_thresh = self.config.get('forecast_threshold', 0.60)
        
        print(f"[*] Simulating {len(df)} candles...")
        
        for i in range(50, len(df)):
            current_bar = df.iloc[i]
            prev_bars = df.iloc[:i+1] # Up to current
            
            high = current_bar['high']
            low = current_bar['low']
            close = current_bar['close']
            time = current_bar['time']
            atr = current_bar['atr_real']
            
            # 1. Check Open Trades for SL/TP Hits
            for t in self.open_trades[:]:
                closed = False
                
                # Check BE / Trailing Stop logic first (simplified check on close)
                if t.type_str == "BUY":
                    if low <= t.sl:
                        t.exit_price = t.sl
                        t.status = "CLOSED_SL"
                        closed = True
                    elif high >= t.tp:
                        t.exit_price = t.tp
                        t.status = "CLOSED_TP"
                        closed = True
                else: # SELL
                    if high >= t.sl:
                        t.exit_price = t.sl
                        t.status = "CLOSED_SL"
                        closed = True
                    elif low <= t.tp:
                        t.exit_price = t.tp
                        t.status = "CLOSED_TP"
                        closed = True
                        
                if closed:
                    t.exit_time = time
                    point_diff = (t.exit_price - t.entry_price) if t.type_str == "BUY" else (t.entry_price - t.exit_price)
                    t.pnl = point_diff * t.lots * 1000 # Fake multiplier for visualization
                    self.balance += t.pnl
                    self.open_trades.remove(t)
                    self.trades.append(t)
                    continue

            # 2. Check for New Entry signals
            if len(self.open_trades) == 0:
                signal = self.strategy.get_entry_signal(prev_bars, "UP" if close > df.iloc[i-1]['close'] else "DOWN") # Mock trend check
                
                if signal:
                    valid = True
                    
                    if use_ml:
                        prob = self.ml_model.predict_proba(prev_bars)
                        if prob < ml_thresh: valid = False
                        
                    if use_forecast and valid:
                        prob = self.forecast_model.predict_direction(prev_bars)
                        if prob < forecast_thresh: valid = False
                        
                    if valid:
                        sl, tp = self.risk_manager.get_dynamic_exit(close, signal, atr)
                        lots = 0.1 # Mock size
                        t = TradeSim(self.ticket_counter, signal, time, close, sl, tp, lots)
                        self.open_trades.append(t)
                        self.ticket_counter += 1

        self.print_report()

    def print_report(self):
        print("\n" + "="*50)
        print(" BACKTEST RESULTS ")
        print("="*50)
        
        total_trades = len(self.trades)
        if total_trades == 0:
            print("No trades executed during this period.")
            return
            
        winners = [t for t in self.trades if t.pnl > 0]
        losers = [t for t in self.trades if t.pnl <= 0]
        
        win_rate = (len(winners) / total_trades) * 100
        gross_profit = sum([t.pnl for t in winners])
        gross_loss = sum([t.pnl for t in losers])
        
        drawdown_list = [self.initial_balance] + [self.initial_balance + sum([x.pnl for x in self.trades[:i]]) for i in range(1, len(self.trades)+1)]
        drawdown = (self.initial_balance - min(drawdown_list)) / self.initial_balance * 100
        
        data = [
            ["Initial Balance", f"${self.initial_balance:,.2f}"],
            ["Final Balance", f"${self.balance:,.2f}"],
            ["Net Profit", f"${self.balance - self.initial_balance:,.2f} ({((self.balance / self.initial_balance) - 1) * 100:.2f}%)"],
            ["Total Trades", total_trades],
            ["Win Rate", f"{win_rate:.1f}%"],
            ["Gross Profit", f"${gross_profit:,.2f}"],
            ["Gross Loss", f"${gross_loss:,.2f}"],
            ["Max Drawdown", f"{drawdown:.2f}%"]
        ]
        
        print(tabulate(data, tablefmt="fancy_grid"))
