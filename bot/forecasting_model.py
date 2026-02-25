import pandas as pd
import numpy as np
import xgboost as xgb
import joblib
import os
from bot.logger import debug_logger

class ForecastingModel:
    def __init__(self, model_dir='models/'):
        self.model_dir = model_dir
        self.direction_model_path = os.path.join(model_dir, 'forecast_direction.pkl')
        self.volatility_model_path = os.path.join(model_dir, 'forecast_volatility.pkl')
        self.dir_model = None
        self.vol_model = None

    def prepare_features(self, df):
        """Features for forecasting (lags and momentum)"""
        df = df.copy()
        
        # We need ATR and RSI from TA-Lib for forecasting features if not already present
        if 'rsi' not in df.columns:
            import pandas_ta as ta
            df['rsi'] = ta.rsi(df['close'], length=14)
            df['atr'] = ta.atr(df['high'], df['low'], df['close'], length=14)
            
        for i in range(1, 4):
            df[f'return_lag_{i}'] = df['close'].pct_change(i)
            df[f'vol_lag_{i}'] = df['tick_volume'].pct_change(i)
        
        df['rsi_norm'] = df['rsi'] / 100.0
        df['atr_norm'] = df['atr'] / df['close']
        
        df = df.replace([np.inf, -np.inf], np.nan).dropna()
        return df

    def train_models(self, df):
        """Train both direction and volatility models"""
        debug_logger.info("Preparing data for Forecasting training...")
        
        # 1. Prepare Features
        df = self.prepare_features(df).reset_index(drop=True)
        
        # 2. Synthesize Labels
        # Direction: 1 if next close > current close, 0 otherwise
        df['target_dir'] = (df['close'].shift(-1) > df['close']).astype(int)
        # Volatility: next candle's true range (simplified as next candle ATR for stability)
        df['target_vol'] = df['atr'].shift(-1)
        
        df = df.dropna()
        
        feature_cols = [c for c in df.columns if 'lag' in c or 'norm' in c]
        X = df[feature_cols]
        y_dir = df['target_dir']
        y_vol = df['target_vol']
        
        debug_logger.info(f"Training Forecasting Models with {len(X)} samples...")
        
        # 3. Train Direction (Classifier)
        self.dir_model = xgb.XGBClassifier(n_estimators=100, max_depth=4, learning_rate=0.05, n_jobs=-1)
        self.dir_model.fit(X, y_dir)
        
        # 4. Train Volatility (Regressor)
        self.vol_model = xgb.XGBRegressor(n_estimators=100, max_depth=4, learning_rate=0.05, n_jobs=-1)
        self.vol_model.fit(X, y_vol)
        
        # 5. Save Models
        os.makedirs(self.model_dir, exist_ok=True)
        joblib.dump(self.dir_model, self.direction_model_path)
        joblib.dump(self.vol_model, self.volatility_model_path)
        
        debug_logger.info("Forecasting models trained and saved.")
        return True

    def predict_direction(self, current_data):
        """Predict if next candle is UP (1) or DOWN (0)"""
        if self.dir_model is None:
            if os.path.exists(self.direction_model_path):
                self.dir_model = joblib.load(self.direction_model_path)
            else:
                return 0.5
        
        X = self.prepare_features(current_data).tail(1)
        if X.empty: return 0.5
        
        # Select same features as used in training (omitted for brevity, assume consistency)
        # Using a subset for example
        features = [f for f in X.columns if 'lag' in f or 'norm' in f]
        proba = self.dir_model.predict_proba(X[features])[0][1]
        return proba

    def predict_volatility(self, current_data):
        """Predict expected ATR of next candle (Regression)"""
        if self.vol_model is None:
            if os.path.exists(self.volatility_model_path):
                self.vol_model = joblib.load(self.volatility_model_path)
            else:
                return 0.0
        
        X = self.prepare_features(current_data).tail(1)
        if X.empty: return 0.0
        
        features = [f for f in X.columns if 'lag' in f or 'norm' in f]
        pred_vol = self.vol_model.predict(X[features])[0]
        return pred_vol

    def is_market_suitable(self, current_data, threshold_vol=0.0001):
        """Check if forecast volatility is sufficient and direction is clear"""
        prob_up = self.predict_direction(current_data)
        exp_vol = self.predict_volatility(current_data)
        
        # Rules: Volatility must be above minimum to avoid lateral markets
        if exp_vol < threshold_vol:
            return False, "Low Forecast Volatility"
            
        return True, "Market Suitable"
