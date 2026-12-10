import os
import time
import random
import threading
import math
import json
import base64
from io import BytesIO

import cv2
import pygame
import speech_recognition as sr
from PIL import Image, ImageDraw, ImageOps
from picamera2 import Picamera2
from luma.core.interface.serial import spi
from luma.lcd.device import ili9486
from gpiozero import Robot, DigitalInputDevice, DigitalOutputDevice
from gpiozero.pins.lgpio import LGPIOFactory
from gtts import gTTS
from openai import OpenAI

os.environ["XDG_RUNTIME_DIR"] = "/run/user/1000"

# --- AI Setup ---
PUTER_TOKEN = os.getenv("PUTER_TOKEN", "YOUR_API_TOKEN_HERE")
client = OpenAI(
    base_url="https://api.puter.com/puterai/openai/v1/",
    api_key=PUTER_TOKEN
)
MODEL = "gemini-2.5-flash"

def ask_ai(prompt, image=None, retries=3):
    for attempt in range(retries):
        try:
            if image is not None:
                buffer = BytesIO()
                image.save(buffer, format="JPEG", quality=95)
                img_b64 = base64.b64encode(buffer.getvalue()).decode("utf-8")
                content = [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_b64}"}}
                ]
            else:
                content = prompt

            res = client.chat.completions.create(
                model=MODEL,
                messages=[
                    {"role": "system", "content": "You are Friday, an autonomous AI navigation robot."},
                    {"role": "user", "content": content}
                ],
                max_tokens=300
            )
            return res.choices[0].message.content.strip()
        except Exception:
            time.sleep(2)
    return "NO"

# --- Hardware Setup ---
serial = spi(port=0, device=0, gpio_DC=24, gpio_RST=25)
device = ili9486(serial, rotate=1)
width, height = 480, 320
current_expression = "normal"

factory = LGPIOFactory()
friday_wheels = Robot(left=(12, 13), right=(19, 16), pin_factory=factory)

TRIG = DigitalOutputDevice(20, pin_factory=factory)
ECHO_CENTER = DigitalInputDevice(21, pin_factory=factory)
ECHO_LEFT = DigitalInputDevice(26, pin_factory=factory)
ECHO_RIGHT = DigitalInputDevice(6, pin_factory=factory)

picam2 = Picamera2()
picam2.configure(picam2.create_still_configuration(main={"size": (640, 480)}))
picam2.start()
time.sleep(3)

pygame.mixer.init()

# --- LCD Expression Rendering ---
def draw_ultra_cute(blink_factor, expr="normal"):
    img = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(img)
    lx, rx, cy = 160, 320, 150
    eh = int(190 * blink_factor)

    for x in [lx, rx]:
        if eh < 30:
            draw.arc([x - 85, cy - 30, x + 85, cy + 30], 0, 180, "black", width=12)
        elif expr == "happy":
            draw.arc([x - 85, cy - 50, x + 85, cy + 50], 180, 360, "black", width=15)
        else:
            draw.ellipse([x - 95, cy - eh // 2, x + 95, cy + eh // 2], "black")
            if eh > 100:
                draw.ellipse([x - 45, cy - 10, x + 45, cy + 70], "white")
            if expr == "detecting":
                draw.ellipse([x - 60, cy - 60, x + 60, cy + 60], outline="blue", width=5)
            elif expr == "thinking":
                draw.ellipse([x - 15, cy - 85, x + 15, cy - 55], "black")
            elif expr == "moving":
                draw.ellipse([x - 20, cy - 20, x + 20, cy + 20], "cyan")
            elif expr == "listening":
                draw.ellipse([x - 20, cy + 30, x + 20, cy + 70], "green")

    device.display(ImageOps.mirror(img))

def lcd_loop():
    while True:
        draw_ultra_cute(1.0, current_expression)
        time.sleep(random.uniform(2.5, 4.5))
        draw_ultra_cute(0.1, current_expression)
        time.sleep(0.12)

# --- Speak Function ---
speak_lock = threading.Lock()

def speak(text):
    def _speak():
        with speak_lock:
            clean = text.replace("*", "").replace("#", "").strip()
            for ch in ["!", "?", ";"]:
                clean = clean.replace(ch, ".")
            sentences = [s.strip() for s in clean.split(".") if s.strip()]
            for sentence in sentences:
                fp = BytesIO()
                gTTS(text=sentence, lang="en", slow=False).write_to_fp(fp)
                fp.seek(0)
                pygame.mixer.music.load(fp)
                pygame.mixer.music.play()
                while pygame.mixer.music.get_busy():
                    time.sleep(0.05)
                time.sleep(0.2)
    threading.Thread(target=_speak, daemon=True).start()

# --- Sensor Functions ---
sensor_lock = threading.Lock()

def get_distance(echo_pin):
    with sensor_lock:
        TRIG.off()
        time.sleep(0.015)
        TRIG.on()
        time.sleep(0.00001)
        TRIG.off()
        start = stop_t = timeout = time.time()
        while not echo_pin.is_active:
            start = time.time()
            if time.time() - timeout > 0.06:
                return 999
        while echo_pin.is_active:
            stop_t = time.time()
            if time.time() - timeout > 0.06:
                return 999
        dist = round(((stop_t - start) * 34300) / 2, 1)
        return dist if 2 <= dist <= 400 else 999

def get_stable_distance(echo_pin, samples=5):
    readings = [get_distance(echo_pin) for _ in range(samples)]
    readings = [d for d in readings if d < 999]
    if not readings:
        return 999
    if len(readings) >= 3:
        readings.remove(max(readings))
        readings.remove(min(readings))
    return round(sum(readings) / len(readings), 1)

# --- Motor Control & Dead Reckoning ---
current_x = 0.0
current_y = 0.0
current_angle = 0.0
SPEED = 0.15
TURN_45 = 0.5
TURN_90 = 1.0

def move_forward_for(seconds):
    global current_x, current_y
    friday_wheels.forward(0.6)
    time.sleep(seconds)
    friday_wheels.stop()
    d = SPEED * seconds
    current_x += d * math.cos(math.radians(current_angle))
    current_y += d * math.sin(math.radians(current_angle))

def rotate_left_for(seconds):
    global current_angle
    friday_wheels.left(1.0)
    time.sleep(seconds)
    friday_wheels.stop()
    time.sleep(0.1)
    current_angle = (current_angle + (seconds / TURN_90) * 90) % 360

def rotate_right_for(seconds):
    global current_angle
    friday_wheels.right(1.0)
    time.sleep(seconds)
    friday_wheels.stop()
    time.sleep(0.1)
    current_angle = (current_angle - (seconds / TURN_90) * 90) % 360

def turn_to_face(target_x, target_y):
    global current_angle
    dx = target_x - current_x
    dy = target_y - current_y
    desired_angle = math.degrees(math.atan2(dy, dx)) % 360
    diff = (desired_angle - current_angle + 360) % 360
    if diff <= 180:
        rotate_left_for((diff / 90.0) * TURN_90)
    else:
        rotate_right_for(((360 - diff) / 90.0) * TURN_90)

def avoid_obstacle():
    speak("Obstacle!")
    friday_wheels.backward(0.5)
    time.sleep(0.3)
    friday_wheels.stop()
    right_dist = get_stable_distance(ECHO_RIGHT)
    left_dist = get_stable_distance(ECHO_LEFT)
    if right_dist > left_dist:
        rotate_right_for(TURN_90)
        move_forward_for(0.4)
        rotate_left_for(TURN_90)
    else:
        rotate_left_for(TURN_90)
        move_forward_for(0.4)
        rotate_right_for(TURN_90)

# --- Navigation ---
def go_to(location_name):
    global current_expression
    with open("room_map.json", "r") as f:
        waypoints = json.load(f)
    matched = next((p for p in waypoints if p.lower() == location_name), None)
    if not matched:
        matched = next((p for p in waypoints if location_name in p.lower()), None)
    if not matched:
        speak(f"I dont know {location_name}")
        return

    target_x = waypoints[matched]["x"]
    target_y = waypoints[matched]["y"]
    speak(f"Going to {matched}")
    current_expression = "moving"
    turn_to_face(target_x, target_y)

    for _ in range(150):
        dx = target_x - current_x
        dy = target_y - current_y
        if math.sqrt(dx**2 + dy**2) <= 0.15:
            speak(f"Reached {matched} Sir")
            return
        center = get_stable_distance(ECHO_CENTER)
        if center < 35:
            avoid_obstacle()
            turn_to_face(target_x, target_y)
        else:
            move_forward_for(0.2)
    speak("Could not reach Sir")

# --- Camera & Object Detection ---
def take_photo():
    for _ in range(3):
        picam2.capture_array()
    arr = picam2.capture_array()
    return Image.fromarray(cv2.cvtColor(arr, cv2.COLOR_BGRA2RGB))

def find_and_go(target):
    global current_expression
    speak(f"Scanning for {target}")
    found = False

    for step in range(8):
        current_expression = "detecting"
        time.sleep(0.6)
        img = take_photo()
        res = ask_ai(f"Is {target} clearly visible? YES or NO.", image=img)
        if "YES" in res.upper():
            speak("Let me confirm")
            time.sleep(0.8)
            confirm = ask_ai(f"Confirm: is {target} here? YES or NO.", image=take_photo())
            if "YES" in confirm.upper():
                found = True
                break
        if step < 7:
            rotate_right_for(TURN_45)

    if found:
        speak(f"Moving towards {target}")
        start = time.time()
        while time.time() - start < 15.0:
            center = get_stable_distance(ECHO_CENTER)
            if center <= 15:
                friday_wheels.stop()
                break
            elif center <= 25:
                friday_wheels.forward(0.15)
            elif center <= 40:
                friday_wheels.forward(0.25)
            elif center <= 70:
                friday_wheels.forward(0.35)
            else:
                friday_wheels.forward(0.5)
        friday_wheels.stop()
        speak(f"I am in front of {target} Sir")
    else:
        speak(f"Sorry could not find {target} Sir")

# --- Voice Command Loop & Main ---
def listen_loop():
    global current_expression
    recognizer = sr.Recognizer()
    recognizer.energy_threshold = 100
    recognizer.dynamic_energy_threshold = False
    recognizer.pause_threshold = 0.8

    with sr.Microphone(device_index=1) as source:
        recognizer.adjust_for_ambient_noise(source, duration=1.0)
        speak("Friday ready Sir")
        while True:
            current_expression = "listening"
            audio = recognizer.listen(source, timeout=None, phrase_time_limit=10)
            current_expression = "thinking"
            cmd = recognizer.recognize_google(audio, language="en-IN").lower()

            if any(w in cmd for w in ["stop", "shutdown"]):
                friday_wheels.stop()
                speak("Stopped Sir")
            elif any(w in cmd for w in ["go to", "move to", "take me to"]):
                place = cmd
                for w in ["go to", "move to", "take me to"]:
                    place = place.replace(w, "").strip()
                go_to(place)
            elif any(w in cmd for w in ["find", "search for", "locate"]):
                obj = cmd
                for w in ["search for", "look for", "find", "locate"]:
                    obj = obj.replace(w, "").strip()
                find_and_go(obj)
            elif any(w in cmd for w in ["what do you see", "describe", "detect"]):
                img = take_photo()
                speak(ask_ai("Describe in 5 words.", image=img))
            else:
                speak(ask_ai(f"Answer in 10 words: {cmd}"))

if __name__ == "__main__":
    threading.Thread(target=lcd_loop, daemon=True).start()
    try:
        listen_loop()
    except KeyboardInterrupt:
        pass
    finally:
        friday_wheels.stop()
        friday_wheels.close()
        picam2.stop()
        pygame.quit()
