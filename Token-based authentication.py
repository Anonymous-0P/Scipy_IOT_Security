import os
import board
import digitalio
import wifi
import socketpool
from adafruit_httpserver import Server, Request, Response, POST
# Wi-Fi credentials and API token
ssid = os.getenv("WIFI_SSID")
password = os.getenv("WIFI_PASSWORD")
TOKEN = os.getenv("API_TOKEN")
# Validate configuration
if not ssid or not password or not TOKEN:
    raise ValueError("Missing credentials or API token in settings.toml")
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
# Authentication function
def authenticated(request):
    supplied_token = request.headers.get(
        "Authorization", ""
    )
    return supplied_token == "Bearer " + TOKEN
# HTML home page
html = """
<!DOCTYPE html>
<html>
<head>
    <title>Secure Pico W IoT Control</title>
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
            border-radius: 12px;
        }
        input {
            width: 85%;
            padding: 12px;
            margin: 10px;
            font-size: 16px;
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
        .on { background: green; }
        .off { background: red; }
        #status {
            font-size: 20px;
            font-weight: bold;
        }
    </style>
</head>
<body>
<div class="container">
    <h1>Secure IoT Control</h1>
    <p>Enter API Token</p>
    <input type="password"
           id="token"
           placeholder="Enter API Token">
    <p id="status">Ready</p>
    <button class="on" onclick="control('on')">
        LED ON
    </button>
    <button class="off" onclick="control('off')">
        LED OFF
    </button>
</div>
<script>
    function control(command) {
        const token = document.getElementById('token').value;
        fetch('/' + command, {
            method: 'POST',
            headers: {
                'Authorization': 'Bearer ' + token
            }
        })
        .then(async response => {
            const message = await response.text();
            document.getElementById('status').innerText =
                message;
            document.getElementById('status').style.color =
                response.ok ? 'green' : 'red';
        })
        .catch(error => {
            document.getElementById('status').innerText =
                'Connection Error';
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
# Authenticated LED ON
@server.route("/on", POST)
def turn_on(request: Request):
    if not authenticated(request):
        print("Unauthorized LED ON request")
        return Response(
            request,
            "Unauthorized - Invalid API Token",
            status=(401, "Unauthorized")
        )
    led.value = True
    print("Authorized request: LED ON")
    return Response(request, "LED ON")
# Authenticated LED OFF
@server.route("/off", POST)
def turn_off(request: Request):
    if not authenticated(request):
        print("Unauthorized LED OFF request")
        return Response(
            request,
            "Unauthorized - Invalid API Token",
            status=(401, "Unauthorized")
        )
    led.value = False
    print("Authorized request: LED OFF")
    return Response(request, "LED OFF")
# Start server
print("Server Started!")
print("Open http://" + str(wifi.radio.ipv4_address))
server.serve_forever(str(wifi.radio.ipv4_address))
