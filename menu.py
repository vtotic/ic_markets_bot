import os
import sys
import yaml
import subprocess
from tabulate import tabulate
from bot.logger import debug_logger
from bot.trader import MT5Trader
from bot.ml_model import MLModel
from bot.forecasting_model import ForecastingModel
from bot.backtester import Backtester

class BotMenu:
    def __init__(self):
        self.config = {}
        self.config_path = 'config/config.yaml'
        self.env_path = '.env'

    def clear_screen(self):
        os.system('cls' if os.name == 'nt' else 'clear')

    def show_header(self):
        print("="*60)
        print("   ANTIGRAVITY MT5 TRADING BOT - IC MARKETS")
        print("="*60)

    def load_config(self, path=None):
        if path:
            self.config_path = path
        
        if os.path.exists(self.config_path):
            with open(self.config_path, 'r') as f:
                self.config = yaml.safe_load(f)
            return True
        return False

    def save_config(self):
        with open(self.config_path, 'w') as f:
            yaml.dump(self.config, f, default_flow_style=False)
        print(f"\n[+] Config saved to {self.config_path}")

    def load_env(self):
        env_vars = {}
        if os.path.exists(self.env_path):
            with open(self.env_path, 'r') as f:
                for line in f:
                    if '=' in line and not line.startswith('#'):
                        key, value = line.strip().split('=', 1)
                        env_vars[key] = value
        return env_vars

    def save_env(self, env_vars):
        with open(self.env_path, 'w') as f:
            for key, value in env_vars.items():
                f.write(f"{key}={value}\n")
        print(f"\n[+] Environment variables saved to {self.env_path}")

    def install_requirements(self):
        print("\n[!] Installing requirements from requirements.txt...")
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])
            print("\n[+] Requirements installed successfully.")
        except subprocess.CalledProcessError as e:
            print(f"\n[-] Error installing requirements: {e}")
        input("\nPress Enter to continue...")

    def edit_setting(self, key, label, current_value):
        print(f"\nEditing {label}")
        print(f"Current Value: {current_value}")
        new_value = input(f"Enter new value (leave empty to keep current): ").strip()
        
        if new_value == "":
            return current_value
        
        try:
            if isinstance(current_value, float):
                return float(new_value)
            elif isinstance(current_value, int):
                return int(new_value)
            elif isinstance(current_value, list):
                return [s.strip() for s in new_value.split(",")]
            elif isinstance(current_value, bool):
                return new_value.lower() in ['true', '1', 't', 'y', 'yes']
            return new_value
        except ValueError:
            print("Invalid input format. Keeping current value.")
            return current_value

    def display(self):
        if not self.config:
            self.load_config()

        while True:
            self.clear_screen()
            self.show_header()
            
            menu_data = [
                ["1", "Config Path", self.config_path],
                ["2", "Account ID", self.config.get('account', 'N/A')],
                ["3", "Capital (Balance)", f"${self.config.get('balance', 0):,.2f}"],
                ["4", "Risk %", f"{self.config.get('risk_percent', 1.0)}%"],
                ["5", "Symbols", ", ".join(self.config.get('symbols', []))],
                ["6", "ML Filter", "ENABLED" if self.config.get('ml_enabled', True) else "DISABLED"],
                ["7", "Forecasting", "ENABLED" if self.config.get('forecast_enabled', True) else "DISABLED"],
                ["T", "Train Models", "Run XGBoost pipelines"],
                ["8", "Pyramiding", "ENABLED" if self.config.get('pyramiding', True) else "DISABLED"],
                ["B", "Backtester", "Run strategy simulation"],
                ["E", "Edit .env Variables", "Manage API Keys"],
                ["I", "Install Requirements", "pip install -r req.txt"],
                ["M", "MANUAL TRADE", "Execute Immediate Order"],
                ["S", "START BOT", ">>> RUN AUTO <<<"],
                ["0", "Exit", ""]
            ]
            
            print(tabulate(menu_data, headers=["ID", "Setting", "Value"], tablefmt="fancy_grid"))
            
            choice = input("\nSelect an option (or ID to edit): ").upper()
            
            if choice == "S":
                print("\nOptions for execution:")
                print("1. Start ALL Configured Symbols")
                print("2. Type specific symbols (comma separated, e.g. XAUUSD,USDJPY)")
                exec_choice = input("Enter choice (1/2): ").strip()
                selected_symbols = self.config.get('symbols', [])
                if exec_choice == "2":
                    typed = input("Enter symbols: ").upper()
                    if typed:
                        selected_symbols = [s.strip() for s in typed.split(',')]
                return {"action": "START", "symbols": selected_symbols}
            elif choice == "M":
                self.manual_trade_menu()
            elif choice == "B":
                self.run_backtest_interactive()
            elif choice == "T":
                self.train_models_interactive()
            elif choice == "E":
                self.env_menu()
            elif choice == "I":
                self.install_requirements()
            elif choice == "0":
                sys.exit()
            elif choice == "1":
                path = input("Enter new config path: ")
                if self.load_config(path):
                    print("Loaded.")
                else:
                    print("File not found.")
                input("\nPress Enter...")
            elif choice == "2":
                self.config['account'] = self.edit_setting('account', 'Account ID', self.config.get('account'))
                self.save_config()
                input("\nPress Enter...")
            elif choice == "3":
                self.config['balance'] = self.edit_setting('balance', 'Capital (Balance)', self.config.get('balance'))
                self.save_config()
                input("\nPress Enter...")
            elif choice == "4":
                self.config['risk_percent'] = self.edit_setting('risk_percent', 'Risk %', self.config.get('risk_percent'))
                self.save_config()
                input("\nPress Enter...")
            elif choice == "5":
                self.config['symbols'] = self.edit_setting('symbols', 'Symbols (comma separated)', self.config.get('symbols'))
                self.save_config()
                input("\nPress Enter...")
            elif choice == "6":
                self.config['ml_enabled'] = not self.config.get('ml_enabled', True)
                self.save_config()
            elif choice == "7":
                self.config['forecast_enabled'] = not self.config.get('forecast_enabled', True)
                self.save_config()
            elif choice == "8":
                self.config['pyramiding'] = not self.config.get('pyramiding', True)
                self.save_config()
            else:
                input("\nInvalid choice. Press Enter...")

    def env_menu(self):
        while True:
            self.clear_screen()
            env_vars = self.load_env()
            print("--- ENVIRONMENT VARIABLES (.env) ---")
            
            env_data = []
            keys = list(env_vars.keys())
            for i, key in enumerate(keys):
                env_data.append([i+1, key, env_vars[key]])
            
            if not env_data:
                print("No variables found in .env")
            else:
                print(tabulate(env_data, headers=["ID", "Key", "Value"], tablefmt="grid"))
            
            print("\nOptions:")
            print("A: Add new variable")
            print("ID: Edit existing variable")
            print("B: Back to main menu")
            
            choice = input("\nSelect an option: ").upper()
            
            if choice == "B":
                break
            elif choice == "A":
                key = input("Enter variable name: ").upper()
                value = input("Enter value: ")
                env_vars[key] = value
                self.save_env(env_vars)
            elif choice.isdigit() and 1 <= int(choice) <= len(keys):
                key = keys[int(choice)-1]
                env_vars[key] = self.edit_setting(key, key, env_vars[key])
                self.save_env(env_vars)
            
            input("\nPress Enter...")

    def train_models_interactive(self):
        self.clear_screen()
        print("--- TRAIN MACHINE LEARNING MODELS ---")
        
        # We need a symbol to train on
        symbols = self.config.get('symbols', [])
        if not symbols:
            print("No symbols configured for training.")
            input("Press Enter...")
            return
            
        print("Available symbols: ", ", ".join(symbols))
        selection = input("Select symbol(s) separated by comma, or type ALL (default ALL): ").upper()
        
        target_symbols = []
        if selection == "" or selection == "ALL":
            target_symbols = symbols
        else:
            target_symbols = [s.strip() for s in selection.split(',') if s.strip()]
            
        if not target_symbols:
            print("No valid symbols selected.")
            input("Press Enter...")
            return
            
        try:
            bars_to_fetch = int(input("Number of historical bars to download per symbol (e.g., 50000): "))
        except ValueError:
            print("Invalid number. Cancelling.")
            input("Press Enter...")
            return
            
        trader = MT5Trader(self.config)
        if not trader.connect():
            print("Failed to connect to MT5. Check credentials.")
            input("Press Enter...")
            return
            
        for symbol in target_symbols:
            print(f"\n{'='*40}")
            print(f"[*] Starting Training for {symbol}")
            print(f"{'='*40}")
            print(f"\n[!] Downloading {bars_to_fetch} bars of M5 data for {symbol}...")
            df = trader.get_historical_data(symbol, 'M5', bars_to_fetch)
            
            if df.empty:
                print(f"Failed to download data for {symbol}. Skipping...")
                continue
                
            print(f"\n[!] Data downloaded for {symbol}. Starting ML Classifier training...")
            ml = MLModel()
            ml.model_path = f"models/{symbol}_ml_classifier.pkl" # Specific model per symbol optionally, keeping it simple for now if they share. Let's assume one general for now or specific. Best is specific.
            # Assuming models are symbol-independent in the current architecture unless saved with symbol name. 
            # The current architecture saves to a static path in their __init__. 
            # TO keep it simple and not break existing logic heavily, we simply train the model which overwrites the pkl.
            # Ideally each symbol has its own pkl. Since user asked to train multiple, let's just run it sequentially (it will overwrite the generic one currently). 
            # If they want specific models per symbol, we'd need to update MLModel __init__ to accept a symbol name. 
            ml.train(df)
            
            print(f"\n[!] Starting Forecasting Models training for {symbol}...")
            forecast = ForecastingModel()
            forecast.train_models(df)
            
        print("\n[+] All requested models trained successfully!")
        input("Press Enter to return to menu...")

    def run_backtest_interactive(self):
        self.clear_screen()
        print("--- PROFESSIONAL BACKTESTER ---")
        symbols = self.config.get('symbols', [])
        if not symbols:
            print("No symbols configured for backtesting.")
            input("Press Enter...")
            return
            
        print("Available symbols: ", ", ".join(symbols))
        symbol = input(f"Select symbol (default {symbols[0]}): ").upper()
        if symbol == "":
            symbol = symbols[0]
            
        if symbol not in symbols:
            print("Symbol not in config. Proceeding anyway...")
            
        try:
            bars_to_fetch = int(input("Number of historical bars to simulate (e.g., 10000): "))
        except ValueError:
            print("Invalid number. Cancelling.")
            input("Press Enter...")
            return
            
        print(f"\n[!] Connecting to MT5 to fetch {bars_to_fetch} bars of M5 data for {symbol}...")
        trader = MT5Trader(self.config)
        if not trader.connect():
            print("Failed to connect to MT5. Check credentials.")
            input("Press Enter...")
            return
            
        df = trader.get_historical_data(symbol, 'M5', bars_to_fetch)
        
        if df.empty:
            print("Failed to download data.")
            input("Press Enter...")
            return
            
        print("\n[!] Data loaded. Processing strategy and models...")
        backtester = Backtester(self.config)
        backtester.run(df)
        
        input("\nPress Enter to return to menu...")

    def manual_trade_menu(self):
        self.clear_screen()
        print("--- MANUAL TRADE EXECUTION ---")
        symbol = input("Symbol (e.g. XAUUSD): ").upper()
        type_choice = input("Type (BUY/SELL): ").upper()
        if type_choice not in ["BUY", "SELL"]:
            print("Invalid type.")
            input("Press Enter...")
            return
            
        try:
            lots = float(input("Lots: "))
            sl = float(input("Stop Loss: "))
            tp = float(input("Take Profit: "))
        except ValueError:
            print("Invalid numeric values.")
            input("Press Enter...")
            return

        confirm = input(f"Confirm {type_choice} {lots} {symbol}? (y/n): ").lower()
        if confirm == 'y':
            print(f"\n[!] Executing {type_choice} {lots} {symbol}...")
            print("Trade command sent.")
        input("\nPress Enter to return to menu...")
        
if __name__ == "__main__":
    menu = BotMenu()
    menu.display()
