"""
╔══════════════════════════════════════════════════════════════╗
║              PROJECT 6: Speech-to-Text App                   ║
║──────────────────────────────────────────────────────────────║
║  INSTALLATION (Option A — Google API, easiest):              ║
║    pip install SpeechRecognition pyaudio                     ║
║    On Linux: sudo apt install portaudio19-dev python3-pyaudio║
║    On Mac:   brew install portaudio && pip install pyaudio   ║
║                                                              ║
║  INSTALLATION (Option B — Whisper, offline):                 ║
║    pip install openai-whisper sounddevice numpy              ║
║    (and set USE_WHISPER = True below)                        ║
║                                                              ║
║  RUN:                                                        ║
║    python project6_speech_to_text.py                       ║
╚══════════════════════════════════════════════════════════════╝
"""

import tkinter as tk
from tkinter import scrolledtext
import threading
import datetime

USE_WHISPER = False      # True → offline Whisper; False → Google SR (needs internet)

# ── Backend ───────────────────────────────────────────────────
class STTBackend:
    def __init__(self):
        self._recording = False

    # ── Google Speech Recognition ──────────────────────────────
    def transcribe_google(self, callback_status, callback_text):
        import speech_recognition as sr
        r = sr.Recognizer()
        callback_status("🎙 Listening…")
        with sr.Microphone() as source:
            r.adjust_for_ambient_noise(source, duration=0.5)
            try:
                audio = r.listen(source, timeout=10, phrase_time_limit=30)
            except sr.WaitTimeoutError:
                callback_status("⏱ Timeout — no speech detected")
                return
        callback_status("⚙ Processing…")
        try:
            text = r.recognize_google(audio)
            callback_text(text)
            callback_status("✓ Done")
        except sr.UnknownValueError:
            callback_status("⚠ Could not understand audio")
        except sr.RequestError as e:
            callback_status(f"⚠ API error: {e}")

    # ── Whisper ────────────────────────────────────────────────
    def transcribe_whisper(self, callback_status, callback_text):
        import sounddevice as sd
        import numpy as np
        import whisper
        import tempfile, wave

        callback_status("🎙 Recording (5 s)…")
        fs = 16000
        duration = 5
        recording = sd.rec(int(duration * fs), samplerate=fs, channels=1, dtype="int16")
        sd.wait()

        callback_status("⚙ Transcribing with Whisper…")
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
            tmp = f.name
        with wave.open(tmp, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(fs)
            wf.writeframes(recording.tobytes())

        model = whisper.load_model("base")
        result = model.transcribe(tmp)
        callback_text(result["text"].strip())
        callback_status("✓ Done")

    def transcribe(self, callback_status, callback_text):
        if USE_WHISPER:
            self.transcribe_whisper(callback_status, callback_text)
        else:
            self.transcribe_google(callback_status, callback_text)


# ── UI ────────────────────────────────────────────────────────
class SpeechToTextApp:
    BG      = "#0f172a"
    SURFACE = "#1e293b"
    ACCENT  = "#38bdf8"
    TEXT    = "#f1f5f9"
    MUTED   = "#64748b"
    SUCCESS = "#4ade80"

    def __init__(self, root):
        self.root = root
        self.root.title("🎙 Speech-to-Text")
        self.root.configure(bg=self.BG)
        self.root.geometry("560x560")
        self.backend = STTBackend()
        self._build_ui()

    def _build_ui(self):
        # Header
        hdr = tk.Frame(self.root, bg=self.SURFACE)
        hdr.pack(fill="x")
        tk.Label(hdr, text="SPEECH → TEXT", font=("Helvetica", 16, "bold"),
                 fg=self.ACCENT, bg=self.SURFACE, pady=12).pack(side="left", padx=20)
        mode = "Whisper (offline)" if USE_WHISPER else "Google SR (online)"
        tk.Label(hdr, text=mode, font=("Helvetica", 9),
                 fg=self.MUTED, bg=self.SURFACE).pack(side="left")

        # Mic visual
        mic_frame = tk.Frame(self.root, bg=self.BG)
        mic_frame.pack(pady=20)
        self.mic_canvas = tk.Canvas(mic_frame, width=100, height=100,
                                    bg=self.BG, highlightthickness=0)
        self.mic_canvas.pack()
        self._draw_mic(active=False)

        # Status
        self.status_var = tk.StringVar(value="Press 'Start Recording' to begin")
        tk.Label(self.root, textvariable=self.status_var,
                 font=("Helvetica", 11), fg=self.MUTED, bg=self.BG,
                 pady=4).pack()

        # Buttons
        btn_row = tk.Frame(self.root, bg=self.BG)
        btn_row.pack(pady=8)

        self.rec_btn = tk.Button(
            btn_row, text="🔴  START RECORDING",
            font=("Helvetica", 12, "bold"),
            bg=self.ACCENT, fg="#0f172a",
            activebackground="#0ea5e9", activeforeground="#0f172a",
            bd=0, padx=24, pady=10, cursor="hand2",
            command=self._start
        )
        self.rec_btn.pack(side="left", padx=6)

        tk.Button(btn_row, text="🗑  CLEAR",
                  font=("Helvetica", 12),
                  bg=self.SURFACE, fg=self.TEXT,
                  activebackground="#334155", activeforeground=self.TEXT,
                  bd=0, padx=20, pady=10, cursor="hand2",
                  command=self._clear).pack(side="left", padx=6)

        # Transcript
        tk.Label(self.root, text="TRANSCRIPT", font=("Helvetica", 9, "bold"),
                 fg=self.MUTED, bg=self.BG).pack(anchor="w", padx=20, pady=(12, 0))

        text_frame = tk.Frame(self.root, bg=self.ACCENT, padx=1, pady=1)
        text_frame.pack(fill="both", expand=True, padx=20, pady=(4, 20))

        self.text_area = scrolledtext.ScrolledText(
            text_frame, font=("Helvetica", 12), bg=self.SURFACE, fg=self.TEXT,
            insertbackground=self.TEXT, bd=0, relief="flat",
            wrap="word", state="disabled"
        )
        self.text_area.pack(fill="both", expand=True, padx=2, pady=2)

    def _draw_mic(self, active: bool):
        c = self.mic_canvas
        c.delete("all")
        color = "#ef4444" if active else self.MUTED
        # body
        c.create_rectangle(38, 20, 62, 65, fill=color, outline="", width=0)
        c.create_oval(25, 30, 75, 75, fill=color, outline="")
        # base
        c.create_line(50, 75, 50, 92, fill=self.MUTED, width=3)
        c.create_line(36, 92, 64, 92, fill=self.MUTED, width=3)
        # ring if active
        if active:
            c.create_oval(15, 15, 85, 85, outline="#ef4444", width=2)

    def _start(self):
        self.rec_btn.configure(state="disabled")
        self._draw_mic(active=True)
        threading.Thread(target=self._record_thread, daemon=True).start()

    def _record_thread(self):
        self.backend.transcribe(
            callback_status=lambda s: self.root.after(0, self.status_var.set, s),
            callback_text=self._append_text
        )
        self.root.after(0, self._done)

    def _append_text(self, text: str):
        ts = datetime.datetime.now().strftime("%H:%M:%S")
        self.root.after(0, self._insert, f"[{ts}] {text}\n")

    def _insert(self, text: str):
        self.text_area.configure(state="normal")
        self.text_area.insert("end", text)
        self.text_area.configure(state="disabled")
        self.text_area.see("end")

    def _done(self):
        self._draw_mic(active=False)
        self.rec_btn.configure(state="normal")

    def _clear(self):
        self.text_area.configure(state="normal")
        self.text_area.delete("1.0", "end")
        self.text_area.configure(state="disabled")
        self.status_var.set("Press 'Start Recording' to begin")


if __name__ == "__main__":
    root = tk.Tk()
    SpeechToTextApp(root)
    root.mainloop()
