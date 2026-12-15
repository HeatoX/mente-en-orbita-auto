import os
import math
import struct
import wave

SFX_DIR = r"C:\Users\PABLO\Desktop\CANALYOUTUBE\KidStoryBot\assets\sfx"
os.makedirs(SFX_DIR, exist_ok=True)
SAMPLE_RATE = 44100

def write_wav(filename, samples):
    filepath = os.path.join(SFX_DIR, filename)
    with wave.open(filepath, "w") as wav_file:
        wav_file.setnchannels(1)  # Mono
        wav_file.setsampwidth(2)  # 16-bit
        wav_file.setframerate(SAMPLE_RATE)
        int_samples = [int(max(-1.0, min(1.0, s)) * 32767.0) for s in samples]
        data = struct.pack(f"<{len(int_samples)}h", *int_samples)
        wav_file.writeframes(data)
    print(f"[OK] SFX creado: {filename}")

def make_magic_twinkle():
    # Cascading high-pitched chime arpeggio
    duration = 1.8
    total_samples = int(duration * SAMPLE_RATE)
    samples = [0.0] * total_samples
    notes = [1046.5, 1318.5, 1567.98, 2093.0, 2637.02, 3135.96]  # C6, E6, G6, C7, E7, G7
    for i, freq in enumerate(notes):
        start = int(i * 0.12 * SAMPLE_RATE)
        for t_idx in range(start, total_samples):
            t = (t_idx - start) / SAMPLE_RATE
            env = math.exp(-3.5 * t)
            # Sine wave + octave overtone + vibrato
            vibrato = math.sin(2 * math.pi * 6 * t) * 8.0
            val = math.sin(2 * math.pi * (freq + vibrato) * t) * 0.4 + math.sin(2 * math.pi * freq * 2 * t) * 0.15
            samples[t_idx] += val * env * 0.25
    write_wav("magia.wav", samples)

def make_bubble_pop():
    # Soft cheerful bubble pop
    duration = 0.35
    total_samples = int(duration * SAMPLE_RATE)
    samples = []
    for i in range(total_samples):
        t = i / SAMPLE_RATE
        env = math.exp(-18 * t)
        freq = 300.0 + 800.0 * (1.0 - t / duration) ** 2
        val = math.sin(2 * math.pi * freq * t) * env * 0.7
        samples.append(val)
    write_wav("pop.wav", samples)

def make_gentle_bell():
    # Warm glockenspiel / bell chime
    duration = 1.5
    total_samples = int(duration * SAMPLE_RATE)
    samples = []
    freq = 1174.66  # D6
    for i in range(total_samples):
        t = i / SAMPLE_RATE
        env = math.exp(-2.8 * t)
        val = (math.sin(2 * math.pi * freq * t) * 0.6 + math.sin(2 * math.pi * freq * 2.75 * t) * 0.2) * env * 0.6
        samples.append(val)
    write_wav("campana.wav", samples)

def make_soft_whoosh():
    # Gentle fairy wind / whoosh
    import random
    duration = 1.2
    total_samples = int(duration * SAMPLE_RATE)
    samples = []
    for i in range(total_samples):
        t = i / SAMPLE_RATE
        env = math.sin(math.pi * (t / duration)) ** 2
        noise = random.uniform(-1, 1)
        # Lowpass filter approximation
        freq = 220 + 300 * math.sin(math.pi * t / duration)
        sine = math.sin(2 * math.pi * freq * t) * 0.3
        samples.append((noise * 0.2 + sine) * env * 0.4)
    write_wav("viento.wav", samples)

def make_splash():
    # Water drop splash
    duration = 0.6
    total_samples = int(duration * SAMPLE_RATE)
    samples = []
    for i in range(total_samples):
        t = i / SAMPLE_RATE
        env = math.exp(-12 * t)
        freq = 600.0 + 900.0 * math.sin(30 * t)
        samples.append(math.sin(2 * math.pi * freq * t) * env * 0.5)
    write_wav("chapoteo.wav", samples)

def make_uplifting_chord():
    # 3-note sweet uplifting harp chord
    duration = 2.0
    total_samples = int(duration * SAMPLE_RATE)
    samples = [0.0] * total_samples
    chords = [523.25, 659.25, 783.99, 1046.50]  # C5, E5, G5, C6
    for i, f in enumerate(chords):
        start = int(i * 0.08 * SAMPLE_RATE)
        for t_idx in range(start, total_samples):
            t = (t_idx - start) / SAMPLE_RATE
            env = math.exp(-2.2 * t)
            samples[t_idx] += math.sin(2 * math.pi * f * t) * env * 0.22
    write_wav("exito.wav", samples)

if __name__ == "__main__":
    print("Sintetizando biblioteca de efectos de sonido infantiles...")
    make_magic_twinkle()
    make_bubble_pop()
    make_gentle_bell()
    make_soft_whoosh()
    make_splash()
    make_uplifting_chord()
    print("¡Biblioteca SFX generada con éxito en:", SFX_DIR)
