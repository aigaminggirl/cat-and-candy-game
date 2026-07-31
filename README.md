# 🐱🍬 Cat & Candy — Guard Cat Motion Sensor Game

A Raspberry Pi project that turns a simple PIR motion sensor into a guard cat protecting a candy jar. A candy robber tries to steal the candy — the longer they hang around, the angrier the cat gets. Walk away and the cat goes back to sleep.

Built for the [AI Gaming Girl](https://youtube.com/@AIGamingGirl) YouTube channel.

![Cat & Candy Thumbnail](thumbnail.png)

## The Demo

A candy jar sits on a table. A PIR motion sensor watches it. A screen next to it shows a cat.

1. **Nobody's around** → Cat is sleeping 😴
2. **Robber approaches the jar** → Cat wakes up, surprised 🙀
3. **Robber keeps reaching for the candy** → Cat gets suspicious 😾
4. **Robber won't leave** → Cat goes FULL ANGRY, alarm goes off 🤬
5. **Robber gives up and walks away** → Cat goes back to sleep 😴

The twist: the sensor can only say 1 (someone's there) or 0 (nobody's there). But the CODE tracks how long the robber stays, and that's what makes the cat angrier over time.

## Hardware

| Part | Purpose |
|------|---------|
| Raspberry Pi (any model) | The brain |
| PIR motion sensor | Detects the robber (outputs 1 or 0) |
| Small display (800x480) | Shows the guard cat's mood |
| USB speaker | Plays cat sounds (meow, hiss, alarm) |
| Cat toy | The guard cat sitting next to the jar |
| Robber toy | The candy thief approaching the jar |
| Candy jar | The thing being guarded 🍬 |

### Wiring

```
PIR Sensor        Raspberry Pi
──────────        ────────────
VCC          →    5V (Pin 2)
GND          →    GND (Pin 6)
OUT          →    GPIO 18 (Pin 12)
```

USB speaker plugs into any USB port.

## How It Works

The PIR sensor can only say two things: **1** (something moved) or **0** (nothing moved). That's it.

But the code adds **time** to that single number. Every 100ms the sensor reads 1, the code adds 0.1 seconds to a running timer. The longer the timer runs, the angrier the cat gets.

### The 4 Moods

| Accumulated Motion | Mood | What Happens |
|-------------------|------|--------------|
| 0s | 😴 Sleepy | Snoring cat, all quiet |
| Any motion | 🙀 Surprised | Cat noticed you! |
| 3+ seconds | 😾 Suspicious | Cat is watching you closely |
| 6+ seconds | 🤬 Angry | ALARM! Hissing cat! |

### The Reset

When the sensor reads 0 for **2 full seconds**, everything resets back to sleepy. This means:

- Random 0 blips during motion (which PIR sensors do) are ignored — they just pause the timer
- You have to actually walk away for 2 seconds to reset the game
- Then you can play again from the start

### Diagram

```
Sensor: 1 1 1 1 1 0 0 1 1 1 1 1 1 1 1 0 0 0 0 0 0 0 0 0 0
         ─────────── ───────────────────
Timer:   0.1 → 0.5s  pause  0.5→3.0→6.0  ──── 2s of 0 ────→ RESET
Mood:    surprised    (hold) suspicious→angry                  sleepy
```

## Setup

### 1. Install dependencies

```bash
sudo apt install mpv
pip install -r requirements.txt
```

### 2. Set up speaker

Find your speaker and unmute:

```bash
aplay -l
amixer -c 2 set 'Speaker' 70% unmute
```

(Replace `2` with your card number if different)

### 3. Add assets

Create an `assets/` folder and add your own MP4 files (one per mood, with audio baked in):

```
assets/
  sleepy_cat.mp4
  surprised_cat.mp4
  suspicious_cat.mp4
  angry_cat.mp4
```

Each MP4 should be a short looping video with audio (cat sounds, music, etc). The script plays them fullscreen via `mpv` on loop.

> **Note:** Assets are not included in this repo. Use any cat animations you like — find them on sites like Tenor, Giphy, or create your own. Convert GIFs to MP4 with:
> ```bash
> ffmpeg -i your_cat.gif -vf "scale=ceil(iw/2)*2:ceil(ih/2)*2" -c:v libx264 -pix_fmt yuv420p your_cat.mp4
> ```
> To add audio to an MP4:
> ```bash
> ffmpeg -i your_cat.mp4 -i meow_sound.wav -c:v copy -c:a aac -shortest output.mp4
> ```

### 4. Run

```bash
DISPLAY=:0 python3 main.py
```

Run via SSH — displays fullscreen on the HDMI-connected screen.

## Customization

### Change mood timing

Edit these values at the top of `main.py`:

```python
SURPRISED_TIME = 0.0     # Any motion → surprised (instant)
SUSPICIOUS_TIME = 3.0    # 3s of accumulated motion → suspicious
ANGRY_TIME = 6.0         # 6s of accumulated motion → angry
RESET_TIME = 2.0         # 2s of no motion → back to sleepy
```

**Make it easier to trigger (for young kids):**
```python
SUSPICIOUS_TIME = 2.0
ANGRY_TIME = 4.0
```

**Make it harder (for a real demo):**
```python
SUSPICIOUS_TIME = 5.0
ANGRY_TIME = 10.0
```

### Change the GPIO pin

If your PIR sensor is wired to a different pin:

```python
PIR_PIN = 18  # Change to your pin number (BCM numbering)
```

### Change the display size

`mpv` handles fullscreen automatically — no configuration needed. It scales GIFs to fit your display natively.

### Change the audio device

Audio plays through the system default `aplay` device. To change which device is default, edit `~/.asoundrc` or use:

```bash
amixer -c <card_number> set 'Speaker' 70% unmute
```

### Add more moods

1. Add a new entry to the `MOODS` dictionary:

```python
MOODS = {
    ...
    "furious": ("furious_cat.gif", "furious_cat.wav"),
}
```

2. Add a new threshold:

```python
FURIOUS_TIME = 10.0
```

3. Update `decide_mood()`:

```python
def decide_mood():
    if motion_time >= FURIOUS_TIME:
        return "furious"
    elif motion_time >= ANGRY_TIME:
        return "angry"
    ...
```

### Change the reset behavior

- **Faster reset** (more forgiving): `RESET_TIME = 1.0`
- **Slower reset** (harder to escape): `RESET_TIME = 4.0`
- **No reset** (always escalates): Remove the reset logic in the main loop

## Troubleshooting

| Problem | Fix |
|---------|-----|
| No sound | Run `amixer -c 2 set 'Speaker' 100% unmute` |
| GIF not displaying | Make sure `mpv` is installed: `sudo apt install mpv` |
| No display from SSH | Use `DISPLAY=:0 python3 main.py` |
| Wrong pin | Check with `gpio readall` or test with a simple script |
| Sensor always reads 1 | Move sensor away from heat sources, adjust sensitivity pot on PIR board |
| Sensor gives random 0s during motion | Normal! The 2s reset timer handles this |

## The Teaching Moment

This project proves that a sensor with only two possible outputs (0 and 1) can create complex behavior when you add **time**. The same principle powers:

- Ring doorbells (motion → send notification)
- Automatic porch lights (motion → turn on, no motion → turn off)
- Garage door safety sensors (motion → stop door)
- School bathroom lights (motion → stay on)

That's **IoT** — sensor + tiny computer + something that reacts.
