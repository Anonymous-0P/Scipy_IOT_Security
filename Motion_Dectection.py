import wifi
import time
import board
import digitalio
import math

TARGET_SSID = "Airtel_THETA_INTERNET"

WINDOW_SIZE = 10
THRESHOLD = 3.0

led = digitalio.DigitalInOut(board.LED)
led.direction = digitalio.Direction.OUTPUT

samples = []

def get_rssi():
    signal = None
    for network in wifi.radio.start_scanning_networks():
        if network.ssid == TARGET_SSID:
            if signal is None or network.rssi > signal:
                signal = network.rssi
    wifi.radio.stop_scanning_networks()
    return signal
while True:

    rssi = get_rssi()
    if rssi is not None:
        samples.append(rssi)
        if len(samples) > WINDOW_SIZE:
            samples.pop(0)
        mean = sum(samples) / len(samples)
        variance = sum(
            (x - mean) ** 2 for x in samples
        ) / len(samples)

        deviation = math.sqrt(variance)
        print("RSSI:", rssi)
        print("Mean:", mean)
        print("Standard deviation:", deviation)

        if len(samples) == WINDOW_SIZE:
            if deviation > THRESHOLD:
                print("Possible motion detected!")
                led.value = True
            else:
                print("Environment stable")
                led.value = False
    else:
        print("Target network unavailable")
        led.value = False
    time.sleep(1)
