# Guía de Instalación: Bot MT5 en macOS

La ejecución de la librería de Python `MetaTrader5` en macOS requiere una configuración específica, ya que la librería está diseñada nativamente para Windows para comunicarse con el terminal MT5.

## Opción 1: Usando Wine (Recomendado para Desarrollo Local)
1. Instala **MetaTrader 5** usando el instalador oficial de IC Markets para macOS (que utiliza Wine).
2. Instala **Python 3.10+** en tu Mac.
3. Para cerrar la brecha de compatibilidad, es posible que necesites ejecutar tu bot dentro del mismo prefijo de Wine o usar una herramienta como `mt5linux` (que funciona en macOS/Linux mediante un puente con un servidor).

## Opción 2: Usando un VPS Windows (Recomendado para Producción)
La forma más fiable de ejecutar este bot es en un VPS con Windows.
1. Instala MetaTrader 5 en el VPS.
2. Clona el código del bot.
3. Instala las dependencias: `pip install -r requirements.txt`.
4. Ejecuta `python main.py`.

## Configuración Rápida
1. **Clona el repositorio.**
2. **Configura el entorno virtual:**
   ```bash
   python -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```
3. **Configura los Ajustes:**
   - Actualiza `config/config_demo.json` con tus credenciales de IC Markets y tokens de Telegram.
4. **Ejecuta el Bot:**
   ```bash
   python main.py
   ```

## Configuración de Telegram
1. Crea un bot a través de [@BotFather](https://t.me/botfather).
2. Obtén tu Chat ID a través de [@userinfobot](https://t.me/userinfobot).
3. Actualiza los archivos de configuración.
