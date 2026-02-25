import asyncio
import requests
from bot.logger import debug_logger

class TelegramNotifier:
    def __init__(self, token, chat_id):
        self.token = token
        self.chat_id = chat_id
        self.base_url = f"https://api.telegram.org/bot{self.token}/sendMessage"

    def send_message(self, message):
        """Send a message to the Telegram chat (Synchronous for simplicity in main loop)"""
        try:
            payload = {
                "chat_id": self.chat_id,
                "text": message,
                "parse_mode": "Markdown"
            }
            response = requests.post(self.base_url, data=payload, timeout=10)
            if response.status_code != 200:
                debug_logger.error(f"Telegram error: {response.text}")
        except Exception as e:
            debug_logger.error(f"Failed to send telegram message: {e}")

    def notify_trade_open(self, symbol, side, lot, price, sl, tp, ml_score, forecast_score):
        msg = (
            f"🚀 *TRADE OPENED*\n"
            f"Symbol: `{symbol}`\n"
            f"Side: *{side}*\n"
            f"Lot: `{lot}`\n"
            f"Price: `{price}`\n"
            f"SL: `{sl}`\n"
            f"TP: `{tp}`\n"
            f"ML Prob: `{ml_score:.2f}%`\n"
            f"Forecast: `{forecast_score:.2f}%`"
        )
        self.send_message(msg)

    def notify_trade_close(self, symbol, profit, reason):
        emoji = "✅" if profit >= 0 else "❌"
        msg = (
            f"{emoji} *TRADE CLOSED*\n"
            f"Symbol: `{symbol}`\n"
            f"Profit: `${profit:.2f}`\n"
            f"Reason: {reason}"
        )
        self.send_message(msg)

    def notify_pyramiding(self, symbol, level, lot):
        msg = (
            f"➕ *PYRAMIDING ADDED*\n"
            f"Symbol: `{symbol}`\n"
            f"Level: `{level}`\n"
            f"New Lot: `{lot}`"
        )
        self.send_message(msg)

    def notify_error(self, error_msg):
        self.send_message(f"⚠️ *ERROR*: {error_msg}")
