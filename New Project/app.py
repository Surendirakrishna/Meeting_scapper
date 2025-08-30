import customtkinter as ctk
import speech_recognition as sr
import threading
import queue
import os
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

class SpeechToTextApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Speech to Text")
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.is_listening = False
        self.recognizer = sr.Recognizer()
        self.microphone = sr.Microphone()
        self.client = Groq(api_key=os.environ.get("GROQ_API_KEY"))

        # A queue to hold audio data
        self.audio_queue = queue.Queue()

        # UI Elements
        self.caption_label = ctk.CTkLabel(root, text="Live Caption:", font=("Helvetica", 12), anchor="w")
        self.caption_label.pack(padx=10, pady=(10, 0), fill='x')

        self.live_caption = ctk.CTkLabel(root, text="", font=("Helvetica", 14, "bold"), wraplength=480, justify="left")
        self.live_caption.pack(padx=10, pady=(0, 10), fill='x')

        self.transcript_label = ctk.CTkLabel(root, text="Full Transcript:", font=("Helvetica", 12), anchor="w")
        self.transcript_label.pack(padx=10, pady=(10, 0), fill='x')

        self.text_area = ctk.CTkTextbox(root, wrap="word", width=60, height=15)
        self.text_area.pack(padx=10, pady=10, fill="both", expand=True)

        self.start_button = ctk.CTkButton(root, text="Start Listening", command=self.start_listening)
        self.start_button.pack(side="left", padx=10, pady=10)

        self.stop_button = ctk.CTkButton(root, text="Stop Listening", command=self.stop_listening, state="disabled")
        self.stop_button.pack(side="right", padx=10, pady=10)

        self.stop_listening_callback = None

    def start_listening(self):
        self.is_listening = True
        self.start_button.configure(state="disabled")
        self.stop_button.configure(state="normal")
        self.text_area.delete("1.0", "end")
        self.live_caption.configure(text="Listening...")

        with self.microphone as source:
            self.recognizer.adjust_for_ambient_noise(source, duration=1)

        # This function will be called in a background thread
        def callback(recognizer, audio):
            if self.is_listening:
                self.audio_queue.put(audio)

        # Start listening in the background
        self.stop_listening_callback = self.recognizer.listen_in_background(self.microphone, callback, phrase_time_limit=5)

        # Start a thread to process the audio queue
        self.processing_thread = threading.Thread(target=self.process_audio_queue)
        self.processing_thread.daemon = True
        self.processing_thread.start()

    def stop_listening(self):
        self.is_listening = False
        if self.stop_listening_callback:
            self.stop_listening_callback(wait_for_stop=False)
            self.stop_listening_callback = None
        
        self.start_button.configure(state="normal")
        self.stop_button.configure(state="disabled")
        self.live_caption.configure(text="Stopped.")

    def process_audio_queue(self):
        while self.is_listening:
            try:
                audio_data = self.audio_queue.get(timeout=1)
                self.root.after(0, self.transcribe, audio_data)
            except queue.Empty:
                continue

    def transcribe(self, audio_data):
        if not self.is_listening:
            return
            
        try:
            # recognize speech using Groq API
            wav_data = audio_data.get_wav_data()
            with open("temp_audio.wav", "wb") as f:
                f.write(wav_data)
            
            with open("temp_audio.wav", "rb") as f:
                transcription = self.client.audio.transcriptions.create(
                    file=("temp_audio.wav", f.read()),
                    model="whisper-large-v3",
                )
            text = transcription.text

            self.live_caption.configure(text=text)
            self.text_area.insert("end", text + "\n")
            self.text_area.see("end") # Scroll to the end
            self.save_to_file(text)
        except Exception as e:
            self.live_caption.configure(text=f"API error; {e}")
        finally:
            if os.path.exists("temp_audio.wav"):
                os.remove("temp_audio.wav")

    def save_to_file(self, text):
        with open("notes.txt", "a") as f:
            f.write(text + "\n")

    def on_closing(self):
        self.stop_listening()
        self.root.destroy()

if __name__ == "__main__":
    root = ctk.CTk()
    app = SpeechToTextApp(root)
    root.protocol("WM_DELETE_WINDOW", app.on_closing)
    root.mainloop()
