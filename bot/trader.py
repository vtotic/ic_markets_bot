try:
    import MetaTrader5 as mt5
    MT5_AVAILABLE = True
except ImportError:
    mt5 = None
    MT5_AVAILABLE = False
import pandas as pd
from bot.logger import debug_logger, trade_logger

class MT5Trader:
    def __init__(self, config):
        self.config = config
        self.account = config['account']
        self.password = config['password']
        self.server = config['server']
        self.magic = 123456

    def connect(self):
        if not MT5_AVAILABLE:
            debug_logger.error("MetaTrader5 library is not installed or not supported (Windows only).")
            return False
            
        if not mt5.initialize():
            debug_logger.error(f"MT5 initialize failed: {mt5.last_error()}")
            return False
            
        authorized = mt5.login(self.account, password=self.password, server=self.server)
        if not authorized:
            debug_logger.error(f"MT5 login failed: {mt5.last_error()}")
            return False
            
        debug_logger.info("MT5 connected successfully.")
        return True

    def get_data(self, symbol, timeframe, n_bars=200):
        tf_map = {
            'M1': mt5.TIMEFRAME_M1,
            'M5': mt5.TIMEFRAME_M5,
            'M15': mt5.TIMEFRAME_M15,
            'H1': mt5.TIMEFRAME_H1
        }
        
        rates = mt5.copy_rates_from_pos(symbol, tf_map.get(timeframe, mt5.TIMEFRAME_M1), 0, n_bars)
        if rates is None:
            debug_logger.warning(f"Failed to get rates for {symbol}")
            return pd.DataFrame()
            
        df = pd.DataFrame(rates)
        df['time'] = pd.to_datetime(df['time'], unit='s')
        return df

    def get_historical_data(self, symbol, timeframe, total_bars=50000):
        """Fetch large amounts of historical data for ML training"""
        debug_logger.info(f"Downloading {total_bars} bars for {symbol} on {timeframe}...")
        tf_map = {
            'M1': mt5.TIMEFRAME_M1,
            'M5': mt5.TIMEFRAME_M5,
            'M15': mt5.TIMEFRAME_M15,
            'H1': mt5.TIMEFRAME_H1
        }
        
        chunk_size = 10000
        all_rates = []
        pos = 0
        
        while pos < total_bars:
            fetch_size = min(chunk_size, total_bars - pos)
            rates = mt5.copy_rates_from_pos(symbol, tf_map.get(timeframe, mt5.TIMEFRAME_M1), pos, fetch_size)
            
            if rates is None or len(rates) == 0:
                break
                
            all_rates.extend(rates)
            pos += len(rates)
            
        if not all_rates:
            debug_logger.warning(f"Failed to fetch historical data for {symbol}")
            return pd.DataFrame()
            
        # Reverse because copy_rates_from_pos fetches backwards from pos 0
        df = pd.DataFrame(all_rates)
        df = df.sort_values(by='time').drop_duplicates(subset='time').reset_index(drop=True)
        df['time'] = pd.to_datetime(df['time'], unit='s')
        debug_logger.info(f"Successfully downloaded {len(df)} historical bars.")
        return df

    def open_trade(self, symbol, side, lot, sl=None, tp=None, comment=""):
        order_type = mt5.ORDER_TYPE_BUY if side == "BUY" else mt5.ORDER_TYPE_SELL
        price = mt5.symbol_info_tick(symbol).ask if side == "BUY" else mt5.symbol_info_tick(symbol).bid
        
        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": float(lot),
            "type": order_type,
            "price": float(price),
            "sl": float(sl) if sl else 0.0,
            "tp": float(tp) if tp else 0.0,
            "magic": self.magic,
            "comment": comment,
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }
        
        result = mt5.order_send(request)
        if result.retcode != mt5.TRADE_RETCODE_DONE:
            debug_logger.error(f"Order failed: {result.comment}")
            return None
            
        trade_logger.info(f"Opened {side} on {symbol}: Lot {lot}, Price {price}, SL {sl}, TP {tp}")
        return result

    def close_trade(self, ticket, comment=""):
        position = mt5.positions_get(ticket=ticket)
        if not position:
            return False
            
        pos = position[0]
        order_type = mt5.ORDER_TYPE_SELL if pos.type == mt5.ORDER_TYPE_BUY else mt5.ORDER_TYPE_BUY
        price = mt5.symbol_info_tick(pos.symbol).bid if pos.type == mt5.ORDER_TYPE_BUY else mt5.symbol_info_tick(pos.symbol).ask
        
        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": pos.symbol,
            "volume": pos.volume,
            "type": order_type,
            "position": ticket,
            "price": price,
            "magic": self.magic,
            "comment": comment,
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }
        
        result = mt5.order_send(request)
        return result.retcode == mt5.TRADE_RETCODE_DONE

    def modify_position(self, ticket, symbol, new_sl, new_tp=None):
        position = mt5.positions_get(ticket=ticket)
        if not position:
            return False
            
        pos = position[0]
        
        request = {
            "action": mt5.TRADE_ACTION_SLTP,
            "symbol": symbol,
            "position": ticket,
            "sl": float(new_sl) if new_sl else pos.sl,
            "tp": float(new_tp) if new_tp else pos.tp,
            "magic": self.magic
        }
        
        result = mt5.order_send(request)
        if result.retcode != mt5.TRADE_RETCODE_DONE:
            debug_logger.error(f"Modify position failed: {result.comment}")
            return False
            
        return True

    def get_positions(self, symbol=None):
        if symbol:
            return mt5.positions_get(symbol=symbol)
        return mt5.positions_get()
