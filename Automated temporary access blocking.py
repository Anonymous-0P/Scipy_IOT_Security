import os
import board
import digitalio
import wifi
import socketpool
import time
import json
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
# Create HTTP server
pool = socketpool.SocketPool(wifi.radio)
server = Server(pool, debug=True)
# Security variables
failed_attempts = 0
blocked_until = 0
alert_until = 0
last_toggle = 0
alert_active = False
block_active = False
normal_led_state = False
# Security configuration
MAX_ATTEMPTS = 3
BLOCK_DURATION = 30
ALERT_DURATION = 5
BLINK_INTERVAL = 0.1
# Security authentication function
def security_check(request):
    global failed_attempts
    global blocked_until, alert_until
    global alert_active, block_active
    global last_toggle
    now = time.monotonic()
    # Check whether access is blocked
    if now < blocked_until:
        print("Request temporarily blocked")
        return 429
    # Read Authorization header
    supplied_token = request.headers.get(
        "Authorization", ""
    )
    # Valid API token
    if supplied_token == "Bearer " + TOKEN:
        failed_attempts = 0
        print("Authentication successful")
        return 200
    # Invalid API token
    failed_attempts += 1
    print("Failed attempts:", failed_attempts)
    # Trigger automatic security response
    if failed_attempts >= MAX_ATTEMPTS:
        blocked_until = now + BLOCK_DURATION
        alert_until = now + ALERT_DURATION
        last_toggle = now
        alert_active = True
        block_active = True
        failed_attempts = 0
        print("SECURITY ALERT: Access blocked")
        print("Access blocked for 30 seconds")
    return 401
# HTML home page
html = """
<!DOCTYPE html>
<html>
<head>
    <title>Pico W Security Automation</title>
    <meta name="viewport"
          content="width=device-width, initial-scale=1">
    <style>
        body {
            font-family: Arial, sans-serif;
            text-align: center;
            background: #f0f2f5;
            padding: 25px;
        }
        .container {
            background: white;
            max-width: 420px;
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
            border: 1px solid #cccccc;
            border-radius: 6px;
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
            font-size: 18px;
            font-weight: bold;
        }
        #security {
            padding: 15px;
            background: lightgreen;
            border-radius: 8px;
            font-weight: bold;
        }
        #countdown {
            font-size: 28px;
            font-weight: bold;
            color: red;
        }
        .monitor {
            background: #eeeeee;
            padding: 15px;
            margin-top: 20px;
            border-radius: 8px;
        }
    </style>
</head>
<body>
<div class="container">
    <h1>Pico W Security Automation</h1>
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
    <div class="monitor">
        <h2>Security Monitor</h2>
        <p id="security">System Normal</p>
        <p>
            Failed Attempts:
            <span id="attempts">0</span> / 3
        </p>
        <p>
            LED Status:
            <span id="ledstatus">OFF</span>
        </p>
        <p>
            Access Status:
            <span id="access">Allowed</span>
        </p>
        <p>Remaining Block Time</p>
        <p id="countdown">0 seconds</p>
    </div>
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
            const status =
                document.getElementById('status');
            status.innerText = message;
            status.style.color =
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
            document.getElementById('countdown')
                    .innerText =
                        data.remaining + ' seconds';
            document.getElementById('ledstatus')
                    .innerText =
                        data.alert ? 'ALERT BLINKING' :
                        data.led ? 'ON' : 'OFF';
            const security =
                document.getElementById('security');
            const access =
                document.getElementById('access');
            if (data.blocked) {
                security.innerText =
                    'SECURITY ALERT: ACCESS BLOCKED';
                security.style.background = 'red';
                security.style.color = 'white';
                access.innerText = 'BLOCKED';
                access.style.color = 'red';
            } else {
                security.innerText = 'System Normal';
                security.style.background =
                    'lightgreen';
                security.style.color = 'black';
                access.innerText = 'ALLOWED';
                access.style.color = 'green';
            }
        })
        .catch(error => {
            document.getElementById('security')
                    .innerText = 'Monitor Disconnected';
        });
    }
    // Update dashboard every second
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
# LED ON endpoint
@server.route("/on", POST)
def turn_on(request: Request):
    global normal_led_state
    result = security_check(request)
    if result == 429:
        return Response(
            request,
            "Access Blocked - Try Again Later",
            status=(429, "Too Many Requests")
        )
    if result == 401:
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
# LED OFF endpoint
@server.route("/off", POST)
def turn_off(request: Request):
    global normal_led_state
    result = security_check(request)
    if result == 429:
        return Response(
            request,
            "Access Blocked - Try Again Later",
            status=(429, "Too Many Requests")
        )
    if result == 401:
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
    now = time.monotonic()
    blocked = now < blocked_until
    remaining = 0
    if blocked:
        remaining = int(blocked_until - now + 0.999)
    data = {
        "failed_attempts": failed_attempts,
        "blocked": blocked,
        "remaining": remaining,
        "alert": now < alert_until,
        "led": normal_led_state
    }
    return Response(
        request,
        json.dumps(data),
        content_type="application/json"
    )
# Start web server
server.start(str(wifi.radio.ipv4_address))
print("Server Started!")
print("Open http://" + str(wifi.radio.ipv4_address))
print("Security Automation Enabled")
# Main automation loop
while True:
    # Process HTTP requests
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
            # Stop LED alert
            alert_active = False
            # Restore previous LED state
            led.value = normal_led_state
            print("LED security alert ended")
    # Automatically unblock access
    if block_active and now >= blocked_until:
        block_active = False
        blocked_until = 0
        failed_attempts = 0
        print("Access automatically restored")
        print("Security system normal")
    time.sleep(0.01)
