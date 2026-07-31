"""
Cat & Candy — Raspberry Pi motion sensor game.

Usage (run on Pi via SSH, displays on HDMI):
    DISPLAY=:0 python3 main.py

Requires: mpv (sudo apt install mpv)
"""

import time
import os
import subprocess
import socket
import json
import wave
import struct
import math
from pathlib import Path

import RPi.GPIO as GPIO

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

PIR_PIN = 18  # GPIO pin wired to PIR sensor OUT

# Paths to assets (relative to this script)
ASSETS_DIR = Path(__file__).parent / "assets"

# Each mood: (video filename, sound filename)
MOODS = {
    "sleepy":     ("sleepy_cat.mp4",     "sleepy_cat.wav"),
    "surprised":  ("surprised_cat.mp4",  "surprised_cat.wav"),
    "suspicious": ("suspicious_cat.mp4", "suspicious_cat.wav"),
    "angry":      ("angry_cat.mp4",      "angry_cat.wav"),
}

# Mood thresholds (accumulated motion time in seconds)
SURPRISED_TIME = 0.0     # Any motion at all → surprised
SUSPICIOUS_TIME = 3.0    # 3s of motion → suspicious
ANGRY_TIME = 6.0         # 6s of motion → angry

# Reset: sensor reads 0 for this long → reset everything
RESET_TIME = 2.0

# Audio
TEST_WAV = "/tmp/guard_cat_test.wav"

# mpv IPC socket
MPV_SOCKET = "/tmp/cat-and-candy-mpv.sock"

# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------

motion_time = 0.0          # Accumulated motion time (seconds)
last_high_time = 0.0       # Last time sensor read 1
last_low_start = 0.0       # When the current run of 0s began
current_mood = "sleepy"
mpv_process = None         # The single mpv process

# ---------------------------------------------------------------------------
# Hardware setup
# ---------------------------------------------------------------------------


def setup_gpio():
    GPIO.setmode(GPIO.BCM)
    GPIO.setup(PIR_PIN, GPIO.IN, pull_up_down=GPIO.PUD_DOWN)


# ---------------------------------------------------------------------------
# Display (single persistent mpv instance with IPC)
# ---------------------------------------------------------------------------


def start_mpv():
    """Start a single mpv instance that stays open. We switch files via IPC."""
    global mpv_process

    # Remove old socket
    if os.path.exists(MPV_SOCKET):
        os.remove(MPV_SOCKET)

    sleepy_path = ASSETS_DIR / MOODS["sleepy"][0]

    mpv_process = subprocess.Popen(
        [
            'mpv',
            '--fullscreen',
            '--loop=inf',
            '--no-osc',
            '--no-terminal',
            '--no-input-default-bindings',
            '--idle=yes',
            '--framedrop=vo',
            f'--input-ipc-server={MPV_SOCKET}',
            str(sleepy_path),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # Wait for IPC socket to become available
    for _ in range(20):
        if os.path.exists(MPV_SOCKET):
            break
        time.sleep(0.2)

    print(f"   ✅ mpv started (PID {mpv_process.pid})")


def mpv_command(cmd):
    """Send a command to mpv via IPC socket."""
    try:
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.settimeout(1)
        sock.connect(MPV_SOCKET)
        payload = json.dumps({"command": cmd}) + "\n"
        sock.sendall(payload.encode())
        sock.close()
    except Exception as e:
        print(f"   ⚠️  mpv IPC error: {e}")


def show_mood(mood):
    """Switch the video file in the running mpv instance."""
    video_path = ASSETS_DIR / MOODS[mood][0]

    if not video_path.exists():
        print(f"   ⚠️  File not found: {video_path}")
        return

    # Replace current file and start playing immediately
    mpv_command(["loadfile", str(video_path), "replace"])


def kill_mpv():
    """Kill the mpv process."""
    global mpv_process
    if mpv_process is not None:
        try:
            mpv_process.kill()
            mpv_process.wait(timeout=2)
        except Exception:
            pass
        mpv_process = None


# ---------------------------------------------------------------------------
# Audio (aplay)
# ---------------------------------------------------------------------------


def play_sound(mood):
    """Play the mood sound via aplay."""
    sound_path = ASSETS_DIR / MOODS[mood][1]
    if sound_path.exists():
        subprocess.Popen(
            ['aplay', str(sound_path)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )


def test_speaker():
    """Generate and play a test tone to verify speaker works."""
    print("🔊 Testing speaker...")

    sample_rate = 44100
    duration = 1
    freq = 440
    samples = []
    for i in range(sample_rate * duration):
        sample = int(32767 * math.sin(2 * math.pi * freq * i / sample_rate))
        samples.append(struct.pack('<h', sample))

    with wave.open(TEST_WAV, 'w') as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(b''.join(samples))

    result = subprocess.run(
        ['aplay', TEST_WAV],
        capture_output=True, text=True, timeout=5
    )

    if result.returncode == 0:
        print("✅ Speaker works!")
    else:
        print(f"❌ aplay failed: {result.stderr.strip()}")


# ---------------------------------------------------------------------------
# Mood logic
# ---------------------------------------------------------------------------


def decide_mood():
    """Determine mood based on accumulated motion time."""
    if motion_time >= ANGRY_TIME:
        return "angry"
    elif motion_time >= SUSPICIOUS_TIME:
        return "suspicious"
    elif motion_time > 0:
        return "surprised"
    else:
        return "sleepy"


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------


def run():
    global motion_time, last_high_time, last_low_start, current_mood

    setup_gpio()
    test_speaker()

    print(f"\n🐱 Starting Cat & Candy...")
    start_mpv()

    print(f"\n🐱 Cat & Candy is watching...")
    print(f"   Surprised: any motion")
    print(f"   Suspicious: {SUSPICIOUS_TIME}s of motion")
    print(f"   ANGRY: {ANGRY_TIME}s of motion")
    print(f"   Resets after {RESET_TIME}s of no motion\n")

    last_print_time = 0.0
    last_tick = time.time()

    try:
        while True:
            now = time.time()
            dt = now - last_tick
            last_tick = now

            raw = GPIO.input(PIR_PIN)

            if raw:
                # Sensor HIGH — accumulate motion time
                motion_time += dt
                last_high_time = now
                last_low_start = 0.0
            else:
                # Sensor LOW
                if last_low_start == 0.0:
                    last_low_start = now

                # Reset if 0 for RESET_TIME seconds
                if last_low_start > 0.0 and (now - last_low_start) >= RESET_TIME:
                    if motion_time > 0:
                        motion_time = 0.0
                        print("   💤 Reset — back to sleep")

            # Print status every 500ms
            if now - last_print_time >= 0.5:
                status = "1 🔴" if raw else "0 ⚪"
                print(f"Raw: {status} | Motion: {motion_time:.1f}s | Mood: {current_mood}")
                last_print_time = now

            # Check mood
            new_mood = decide_mood()

            if new_mood != current_mood:
                current_mood = new_mood
                print(f"   >>> MOOD: {current_mood.upper()}")
                show_mood(current_mood)
                play_sound(current_mood)

            time.sleep(0.1)  # Poll at 10 Hz

    except KeyboardInterrupt:
        print("\n😴 Cat & Candy going to sleep. Bye!")
    finally:
        kill_mpv()
        GPIO.cleanup()


if __name__ == "__main__":
    run()
