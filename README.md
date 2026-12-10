# FRIDAY — Smart Autonomous Robotic AI System (SARAS)

An AI-powered indoor autonomous navigation and human-robot interaction (HRI) platform built on **Raspberry Pi 3B+**. **FRIDAY** integrates natural voice commands, multimodal vision-language object detection (**Gemini 2.5 Flash**), 3-sensor ultrasonic obstacle avoidance, dead-reckoning room navigation, and animated LCD facial expressions.

---

## Key Features
- **Voice-Controlled Navigation:** Uses a USB microphone and Google Speech Recognition (`en-IN`) to parse natural commands (e.g., *"Go to kitchen"*, *"Find my bottle"*) and navigate using coordinates stored in `room_map.json`.
- **Two-Stage AI Object Detection:** Scans 360 degrees (45-degree increments) with a Raspberry Pi Camera (`640x480`) and queries **Gemini 2.5 Flash** using a double-confirmation protocol to eliminate false positives (**96% accuracy** in good lighting).
- **Multi-Sensor Obstacle Avoidance:** Three **HC-SR04** ultrasonic sensors (Center, Left, Right) provide directional awareness and autonomous detour pathing (**96% avoidance success rate**).
- **Expressive LCD HRI:** A 3.5-inch **ILI9486 SPI TFT LCD** renders real-time animated expressions (`idle`, `listening`, `thinking`, `detecting`, `moving`, `happy`) on a dedicated daemon thread.
- **2D Simulation Dashboard:** Includes a custom 2D room simulation interface for testing navigation trajectories, live ultrasonic sensor distances, and obstacle avoidance logs prior to hardware deployment.

---

## Hardware Architecture & GPIO Mapping
| Component | Specification | Raspberry Pi Connection |
| :--- | :--- | :--- |
| **Compute Unit** | Raspberry Pi 3B+ (1.4GHz Quad-Core) | Central Controller |
| **Motor Driver & Motors** | L293D / L298N + 4x BO DC Gear Motors | Left: `GPIO 12, 13` \| Right: `GPIO 19, 16` |
| **Ultrasonic Sensors (x3)** | HC-SR04 (Center, Left, Right) | Shared TRIG: `GPIO 20` \| ECHO: `21, 26, 6` |
| **Display** | 3.5" ILI9486 TFT LCD (480x320) | SPI (`DC: GPIO 24`, `RST: GPIO 25`) |
| **Camera** | Raspberry Pi Camera Module | CSI Port (`Picamera2`) |
| **Audio I/O** | USB Microphone + Dual 3W Speakers | USB & 3.5mm Audio Jack (`gTTS` + `Pygame`) |
| **Power** | 5V/2A Power Bank (Pi) + 2x 18650 Li-ion (Motors) | Dual isolated power rails |

---

## Setup & Installation
1. **Clone the repository:**
   `git clone [https://github.com/Cherukur-Eswar-Rao/Smart-autonomous-Robotic-ai-system-SARAS.git](https://github.com/Cherukur-Eswar-Rao/Smart-autonomous-Robotic-ai-system-SARAS.git)`
   `cd Smart-autonomous-Robotic-ai-system-SARAS`

2. **Install dependencies:**
   `pip install -r requirements.txt`

3. **Configure environment variables:**
   `export PUTER_TOKEN="your_api_token_here"`

4. **Run the system:**
   `python3 main.py`

---

## Active Development Roadmap
- [ ] Upgrade dead-reckoning navigation with optical wheel encoders for closed-loop odometry
- [ ] Add local edge-vision fallback (OpenCV / lightweight object detection) when network latency spikes
- [ ] Expand the 2D simulation interface to stream live WebSocket telemetry from the physical Raspberry Pi
- [ ] Refactor monolithic control loop into modular Python packages (`navigation/`, `vision/`, `hardware/`)
