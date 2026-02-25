import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestClassifier
import xgboost as xgb
import joblib
import os
from bot.logger import debug_logger

class MLModel:
    def __init__(self, model_path='models/ml_classifier.pkl'):
        self.model_path = model_path
        self.model = None
        self.features = ['rsi', 'atr', 'macd_h', 'bb_width', 'momentum', 'vol_ratio']

    def prepare_features(self, df):
        """Extract features from dataframe for ML"""
        df = df.copy()
        df['macd_h'] = df['MACDh_12_26_9']
        df['bb_width'] = (df['BBU_20_2.0'] - df['BBL_20_2.0']) / df['BBM_20_2.0']
        df['momentum'] = df['close'].diff(3)
        df['vol_ratio'] = df['tick_volume'] / df['vol_ema']
        
        # Clean data
        df = df.replace([np.inf, -np.inf], np.nan).dropna()
        return df[self.features]

    def train(self, df):
        """
        Train the model with historical data.
        df: DataFrame with OHLCV data spanning a large period.
        """
        debug_logger.info("Preparing data for ML training...")
        
        # 1. Calculate features using the strategy logic (or TA-Lib)
        import pandas_ta as ta
        df['ema_50'] = ta.ema(df['close'], length=50)
        df['ema_200'] = ta.ema(df['close'], length=200)
        macd = ta.macd(df['close'])
        df = pd.concat([df, macd], axis=1)
        bb = ta.bbands(df['close'], length=20, std=2)
        df = pd.concat([df, bb], axis=1)
        df['rsi'] = ta.rsi(df['close'], length=14)
        df['atr'] = ta.atr(df['high'], df['low'], df['close'], length=14)
        df['vol_ema'] = ta.ema(df['tick_volume'], length=20)
        
        # 2. Synthesize Labels (Future returns)
        # Assuming a trade is "good" (1) if the max high in next 10 candles > 2*ATR 
        # BEFORE the min low drops below 1*ATR (Simulated 1:2 RR)
        
        df = df.dropna().reset_index(drop=True)
        targets = []
        
        for i in range(len(df) - 15):
            current_close = df.loc[i, 'close']
            current_atr = df.loc[i, 'atr']
            
            future_window = df.loc[i+1:i+10]
            max_high = future_window['high'].max()
            min_low = future_window['low'].min()
            
            # Simplified target for BUY scenario only for demonstration
            # In a full algo, we need separate logic for BUY vs SELL
            if max_high >= current_close + (current_atr * 2) and min_low >= current_close - current_atr:
                targets.append(1)
            else:
                targets.append(0)
                
        # Append padding to match lengths
        targets.extend([0] * 15)
        df['target'] = targets
        
        # 3. Extract Features
        X = self.prepare_features(df).iloc[:-15]
        y = df['target'].iloc[:-15].loc[X.index] # Align indexes
        
        debug_logger.info(f"Training XGBoost with {len(X)} samples... (Positive class: {sum(y)})")
        
        self.model = xgb.XGBClassifier(n_estimators=100, max_depth=5, learning_rate=0.1, n_jobs=-1)
        self.model.fit(X, y)
        
        os.makedirs(os.path.dirname(self.model_path), exist_ok=True)
        joblib.dump(self.model, self.model_path)
        debug_logger.info(f"Model saved to {self.model_path}")
        return True

    def load(self):
        if os.path.exists(self.model_path):
            self.model = joblib.load(self.model_path)
            return True
        return False

    def predict_proba(self, current_data):
        if self.model is None:
            if not self.load():
                return 0.5 # Neutral if no model
        
        X = self.prepare_features(current_data).tail(1)
        if X.empty:
            return 0.5
            
        proba = self.model.predict_proba(X)[0][1] # Probability of "1"
        return proba
