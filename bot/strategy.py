import pandas as pd
import pandas_ta as ta
import numpy as np
from bot.logger import debug_logger

class TradingStrategy:
    def __init__(self, config):
        self.config = config
        self.ema_fast = 50
        self.ema_slow = 200
        
    def calculate_indicators(self, df):
        """Calculate indicators for a given dataframe"""
        if df.empty:
            return df
            
        # EMAs
        df['ema_50'] = ta.ema(df['close'], length=self.ema_fast)
        df['ema_200'] = ta.ema(df['close'], length=self.ema_slow)
        
        # MACD
        macd = ta.macd(df['close'])
        df = pd.concat([df, macd], axis=1)
        
        # Bollinger Bands
        bb = ta.bbands(df['close'], length=20, std=2)
        df = pd.concat([df, bb], axis=1)
        
        # RSI
        df['rsi'] = ta.rsi(df['close'], length=14)
        
        # ATR
        df['atr'] = ta.atr(df['high'], df['low'], df['close'], length=14)
        
        # Volume EMA
        df['vol_ema'] = ta.ema(df['tick_volume'], length=20)
        
        return df

    def get_trend_signal(self, df_15m):
        """Determine trend on 15m (Primary Filter)"""
        last = df_15m.iloc[-1]
        if last['ema_50'] > last['ema_200']:
            return "BULLISH"
        elif last['ema_50'] < last['ema_200']:
            return "BEARISH"
        return "NEUTRAL"

    def check_confirmation(self, df_5m, trend):
        """Confirm entry on 5m"""
        last = df_5m.iloc[-1]
        if trend == "BULLISH":
            # MACD Histogram positive or crossing up
            if last['MACDh_12_26_9'] > 0:
                return True
        elif trend == "BEARISH":
            if last['MACDh_12_26_9'] < 0:
                return True
        return False

    def get_entry_signal(self, df_1m, trend):
        """Precise entry on 1m"""
        last = df_1m.iloc[-1]
        prev = df_1m.iloc[-2]
        
        if trend == "BULLISH":
            # Price touches or is below lower BB
            touch_bb = last['close'] <= last['BBL_20_2.0']
            # RSI oversold or turning up
            rsi_ok = last['rsi'] < 40
            # MACD cross up
            macd_cross = last['MACD_12_26_9'] > last['MACDs_12_26_9'] and prev['MACD_12_26_9'] <= prev['MACDs_12_26_9']
            
            if touch_bb or rsi_ok or macd_cross:
                return "BUY"
                
        elif trend == "BEARISH":
            # Price touches or is above upper BB
            touch_bb = last['close'] >= last['BBU_20_2.0']
            # RSI overbought or turning down
            rsi_ok = last['rsi'] > 60
            # MACD cross down
            macd_cross = last['MACD_12_26_9'] < last['MACDs_12_26_9'] and prev['MACD_12_26_9'] >= prev['MACDs_12_26_9']
            
            if touch_bb or rsi_ok or macd_cross:
                return "SELL"
                
        return None

    def analyze(self, dfs):
        """
        dfs is a dict: {'1m': df, '5m': df, '15m': df}
        Returns: 'BUY', 'SELL', or None
        """
        trend = self.get_trend_signal(dfs['15m'])
        if trend == "NEUTRAL":
            return None
            
        confirmed = self.check_confirmation(dfs['5m'], trend)
        if not confirmed:
            return None
            
        signal = self.get_entry_signal(dfs['1m'], trend)
        return signal
