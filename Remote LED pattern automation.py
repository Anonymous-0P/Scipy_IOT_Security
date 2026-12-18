import os
import board
import digitalio
import wifi
import socketpool
import time
from adafruit_httpserver import Server, Request, Response
# Wi-Fi credentials
ssid = os.getenv("WIFI_SSID")
password = os.getenv("WIFI_PASSWORD")
# Check Wi-Fi credentials
if not ssid or not password:
    raise ValueError("Wi-Fi credentials missing in settings.toml")
# LED setup
led = digitalio.DigitalInOut(board.LED)
led.direction = digitalio.Direction.OUTPUT
led.value = False
# Connect to Wi-Fi
print("Connecting to Wi-Fi...")
wifi.radio.connect(ssid, password)
print("Wi-Fi Connected!")
print("IP Address:", wifi.radio.ipv4_address)
# Create web server
pool = socketpool.SocketPool(wifi.radio)
server = Server(pool, debug=True)
# Automation variables
mode = "off"
interval = 1
last_toggle = time.monotonic()
# HTML home page
html = """
<!DOCTYPE html>
<html>
<head>
    <title>Pico W IoT Control</title>
    <meta name="viewport"
          content="width=device-width, initial-scale=1">
    <style>
        body {
            font-family: Arial, sans-serif;
            text-align: center;
            background: #f0f2f5;
            padding: 30px;
        }
        .container {
            background: white;
            max-width: 400px;
            margin: auto;
            padding: 25px;
            border-radius: 15px;
            box-shadow: 0 4px 10px #cccccc;
        }
        button {
            width: 90%;
            padding: 15px;
            margin: 8px;
            font-size: 18px;
            color: white;
            border: none;
            border-radius: 8px;
            cursor: pointer;
        }
        .on   { background: green; }
        .off  { background: red; }
        .slow { background: orange; }
        .fast { background: blue; }
        #status {
            font-size: 22px;
            font-weight: bold;
        }
    </style>
</head>
<body>
<div class="container">
    <h1>Pico W IoT Control</h1>
    <p id="status">Ready</p>
    <button class="on" onclick="control('on')">
        LED ON
    </button>
    <button class="off" onclick="control('off')">
        LED OFF
    </button>
    <button class="slow" onclick="control('slow')">
        Slow Blink
    </button>
    <button class="fast" onclick="control('fast')">
        Fast Blink
    </button>
</div>
<script>
    function control(command) {
        fetch('/' + command, {cache: 'no-store'})
        .then(response => {
            if (!response.ok) {
                throw new Error('Request failed');
            }
            return response.text();
        })
        .then(data => {
            document.getElementById('status')
                    .innerText = data;
        })
        .catch(error => {
            document.getElementById('status')
                    .innerText = "Connection Error";
        });
    }
</script>
</body>
</html>
"""
# Home page
@server.route("/")
def home(request: Request):
    return Response(
        request,
        html,
        content_type="text/html"
    )
# Slow blinking
@server.route("/slow")
def slow(request: Request):
    global mode, interval, last_toggle
    mode = "blink"
    interval = 1
    last_toggle = time.monotonic()
    led.value = True
    return Response(request, "Slow Blinking")
# Fast blinking
@server.route("/fast")
def fast(request: Request):
    global mode, interval, last_toggle
    mode = "blink"
    interval = 0.2
    last_toggle = time.monotonic()
    led.value = True
    return Response(request, "Fast Blinking")
# LED ON
@server.route("/on")
def on(request: Request):
    global mode
    mode = "on"
    led.value = True
    return Response(request, "LED ON")
# LED OFF
@server.route("/off")
def off(request: Request):
    global mode
    mode = "off"
    led.value = False
    return Response(request, "LED OFF")
# Start server
server.start(str(wifi.radio.ipv4_address))
print("Server Started!")
print("Open http://" + str(wifi.radio.ipv4_address))
# Main automation loop
while True:
    server.poll()
    now = time.monotonic()
    if mode == "blink":
        if now - last_toggle >= interval:
            led.value = not led.value
            last_toggle = now
