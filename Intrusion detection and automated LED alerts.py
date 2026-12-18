import os
import board
import digitalio
import wifi
import socketpool
import time
from adafruit_httpserver import Server, Request, Response, POST
# Wi-Fi credentials and API token
ssid = os.getenv("WIFI_SSID")
password = os.getenv("WIFI_PASSWORD")
TOKEN = os.getenv("API_TOKEN")
# Validate configuration
if not ssid or not password or not TOKEN:
    raise ValueError("Missing configuration in settings.toml")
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
# Security variables
failed_attempts = 0
alert_until = 0
last_toggle = 0
alert_active = False
# Normal LED state
normal_led_state = False
# Security configuration
MAX_ATTEMPTS = 3
ALERT_DURATION = 5
BLINK_INTERVAL = 0.1
# Authentication function
def authenticated(request):
    global failed_attempts
    global alert_until
    global last_toggle
    global alert_active
    supplied_token = request.headers.get(
        "Authorization", ""
    )
    # Valid authentication
    if supplied_token == "Bearer " + TOKEN:
        failed_attempts = 0
        print("Authentication successful")
        return True
    # Invalid authentication
    failed_attempts += 1
    print("Failed authentication:", failed_attempts)
    # Trigger security alert
    if failed_attempts >= MAX_ATTEMPTS:
        print("SECURITY ALERT: Suspicious activity")
        alert_until = time.monotonic() + ALERT_DURATION
        last_toggle = time.monotonic()
        alert_active = True
        failed_attempts = 0
    return False
# HTML home page
html = """
<!DOCTYPE html>
<html>
<head>
    <title>Pico W IoT Security</title>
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
            box-shadow: 0 4px 10px #cccccc;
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
        .on {
            background: green;
        }
        .off {
            background: red;
        }
        #status {
            font-size: 20px;
            font-weight: bold;
        }
        #security {
            padding: 12px;
            background: #eeeeee;
            border-radius: 8px;
            font-weight: bold;
        }
    </style>
</head>
<body>
<div class="container">
    <h1>Pico W IoT Security</h1>
    <p>Token-Based Authentication</p>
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
    <h3>Security Monitor</h3>
    <p id="security">System Normal</p>
    <p>
        Failed Attempts:
        <span id="attempts">0</span> / 3
    </p>
</div>
<script>
    function control(command) {
        const token =
            document.getElementById('token').value;
        fetch('/' + command, {
            method: 'POST',
            headers: {
                'Authorization': 'Bearer ' + token
            }
        })
        .then(async response => {
            const message = await response.text();
            document.getElementById('status')
                    .innerText = message;
            document.getElementById('status')
                    .style.color =
                        response.ok ? 'green' : 'red';
            updateSecurity();
        })
        .catch(error => {
            document.getElementById('status')
                    .innerText = 'Connection Error';
        });
    }
    function updateSecurity() {
        fetch('/security', {cache: 'no-store'})
        .then(response => response.json())
        .then(data => {
            document.getElementById('attempts')
                    .innerText = data.failed_attempts;
            const security =
                document.getElementById('security');
            if (data.alert) {
                security.innerText = 'SECURITY ALERT!';
                security.style.background = 'red';
                security.style.color = 'white';
            } else {
                security.innerText = 'System Normal';
                security.style.background = 'lightgreen';
                security.style.color = 'black';
            }
        })
        .catch(error => {
            document.getElementById('security')
                    .innerText = 'Monitor Disconnected';
        });
    }
    // Automatically update security status
    setInterval(updateSecurity, 1000);
    updateSecurity();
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
    global normal_led_state
    if not authenticated(request):
        return Response(
            request,
            "Unauthorized - Invalid API Token",
            status=(401, "Unauthorized")
        )
    normal_led_state = True
    if not alert_active:
        led.value = True
    print("Authorized command: LED ON")
    return Response(request, "LED ON")
# Authenticated LED OFF
@server.route("/off", POST)
def turn_off(request: Request):
    global normal_led_state
    if not authenticated(request):
        return Response(
            request,
            "Unauthorized - Invalid API Token",
            status=(401, "Unauthorized")
        )
    normal_led_state = False
    if not alert_active:
        led.value = False
    print("Authorized command: LED OFF")
    return Response(request, "LED OFF")
# Security monitoring endpoint
@server.route("/security")
def security_status(request: Request):
    alert = "true" if alert_active else "false"
    data = (
        '{"failed_attempts": '
        + str(failed_attempts)
        + ', "alert": '
        + alert
        + '}'
    )
    return Response(
        request,
        data,
        content_type="application/json"
    )
# Start server
server.start(str(wifi.radio.ipv4_address))
print("Server Started!")
print("Open http://" + str(wifi.radio.ipv4_address))
print("Security Monitoring Enabled")
# Main automation loop
while True:
    # Process incoming HTTP requests
    server.poll()
    now = time.monotonic()
    # Security alert automation
    if alert_active:
        if now < alert_until:
            # Rapid LED blinking
            if now - last_toggle >= BLINK_INTERVAL:
                led.value = not led.value
                last_toggle = now
        else:
            # Stop security alert
            alert_active = False
            # Restore normal LED state
            led.value = normal_led_state
            print("Security alert ended")
            print("Normal operation restored")
    time.sleep(0.01)
