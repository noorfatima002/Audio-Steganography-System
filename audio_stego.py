import numpy as np
import sounddevice as sd
from scipy.io.wavfile import write, read
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog
from cryptography.fernet import Fernet
import base64
import hashlib
import os
import threading
from datetime import datetime

# GLOBAL VARIABLES

selected_audio = ""
recording = False
audio_frames = []
fs = 44100
failed_attempts = 0
MAX_ATTEMPTS = 3

# KEY SYSTEM

def get_key(password):
    return base64.urlsafe_b64encode(
        hashlib.sha256(password.encode()).digest()
    )


def encrypt_message(message, password):
    return Fernet(get_key(password)).encrypt(message.encode())


def decrypt_message(encrypted_message, password):
    return Fernet(get_key(password)).decrypt(encrypted_message).decode()



# RECORDING CALLBACK

def callback(indata, frames, time, status):
    global audio_frames
    if recording:
        audio_frames.append(indata.copy())


# START RECORDING

def start_recording():
    global recording, audio_frames

    audio_frames = []
    recording = True

    wave_animation()

    threading.Thread(target=record_thread, daemon=True).start()


def record_thread():
    global recording

    with sd.InputStream(
        samplerate=fs,
        channels=1,
        dtype='int16',
        callback=callback
    ):
        while recording:
            sd.sleep(100)



# STOP RECORDING 

def stop_recording():
    global recording, selected_audio

    recording = False

    if len(audio_frames) == 0:
        return

    audio_data = np.concatenate(audio_frames, axis=0)

    # ✅ UNIQUE RECORDING NAME
    filename = "recording_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".wav"

    write(filename, fs, audio_data)

    selected_audio = filename

    file_label.config(text=f"🎤 {filename}")

    messagebox.showinfo("Success", f"Recording saved as:\n{filename}")



# WAVE ANIMATION

def wave_animation():
    if not recording:
        return

    canvas.delete("all")

    width = 320
    center_y = 45

    for x in range(10, width, 8):
        line_height = np.random.randint(10, 45)
        canvas.create_line(
            x,
            center_y - line_height / 2,
            x,
            center_y + line_height / 2,
            fill="#00FFAA",
            width=3
        )

    root.after(120, wave_animation)



# BINARY CONVERTERS

def bytes_to_binary(data):
    return ''.join(format(byte, '08b') for byte in data)


def binary_to_bytes(binary_data):
    return bytes(
        int(binary_data[i:i+8], 2)
        for i in range(0, len(binary_data), 8)
    )


def check_password_strength(event=None):

    pwd = password_entry.get()

    if len(pwd) < 6:
        strength_label.config(text="Weak Password", fg="red")

    elif len(pwd) < 10:
        strength_label.config(text="Medium Password", fg="orange")

    else:
        strength_label.config(text="Strong Password", fg="green")
# FILE NAME

def ask_save_filename():
    name = simpledialog.askstring(
        "Save Encrypted File",
        "Enter file name (without extension):"
    )

    if not name:
        name = "encrypted_audio"

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    return f"{name}_{timestamp}.wav"



# ENCODE AUDIO

def encode_audio(audio_path, secret_message, password):

    try:
        encrypted_message = encrypt_message(secret_message, password)
        binary_message = bytes_to_binary(encrypted_message) + "1111111111111110"

        rate, audio = read(audio_path)

        if len(audio.shape) > 1:
            audio = audio[:, 0]

        audio = np.array(audio, dtype=np.int16)

        if len(binary_message) > len(audio):
            messagebox.showerror("Error", "Message too large for audio")
            return

        modified_audio = np.copy(audio)

        index = 0
        for i in range(len(modified_audio)):
            if index < len(binary_message):
                modified_audio[i] = (modified_audio[i] & ~1) | int(binary_message[index])
                index += 1

        # ✅ UNIQUE ENCRYPTED FILE NAME
        output_file = ask_save_filename()

        write(output_file, rate, modified_audio)

        messagebox.showinfo(
            "Success",
            f"Encrypted file saved as:\n{output_file}"
        )

        message_entry.delete("1.0", tk.END)
        password_entry.delete(0, tk.END)

    except Exception as e:
        messagebox.showerror("Error", str(e))



# DECODE AUDIO (SAFE FIX)

def decode_audio(audio_path, password):

    try:
        rate, audio = read(audio_path)

        if len(audio.shape) > 1:
            audio = audio[:, 0]

        audio = np.array(audio, dtype=np.int16)

        # ✅ SAFE BIT EXTRACTION
        binary = ''.join(str(int(sample) & 1) for sample in audio)

        delimiter = "1111111111111110"
        end = binary.find(delimiter)

        if end == -1:
            messagebox.showerror("Error", "No hidden message found")
            return

        hidden_binary = binary[:end]
        hidden_bytes = binary_to_bytes(hidden_binary)

        message = decrypt_message(hidden_bytes, password)

        output_label.config(text=f"🔓 Hidden Message:\n{message}")

    except Exception:
           raise Exception("Wrong Password")
    



# BROWSE FILE

def browse_audio():
    global selected_audio

    file_path = filedialog.askopenfilename(filetypes=[("WAV Files", "*.wav")])

    if file_path:
        selected_audio = file_path
        file_label.config(text=os.path.basename(file_path))



# BUTTON ACTIONS

def encode_button():

    if not selected_audio:
        messagebox.showerror("Error", "Select audio first")
        return

    msg = message_entry.get("1.0", tk.END).strip()
    pwd = password_entry.get()

    if not msg or not pwd:
        messagebox.showerror("Error", "Enter message and password")
        return

    encode_audio(selected_audio, msg, pwd)


def decode_button():

    global failed_attempts

    if failed_attempts >= MAX_ATTEMPTS:
        messagebox.showerror(
            "Blocked",
            "Maximum login attempts reached!"
        )
        return

    if not selected_audio:
        messagebox.showerror(
            "Error",
            "Select encrypted audio"
        )
        return

    pwd = password_entry.get()

    if not pwd:
        messagebox.showerror(
            "Error",
            "Enter password"
        )
        return

    try:

        decode_audio(selected_audio, pwd)

        failed_attempts = 0

    except:

        failed_attempts += 1

        remaining = MAX_ATTEMPTS - failed_attempts

        messagebox.showerror(
            "Wrong Password",
            f"Attempts Remaining: {remaining}"
        )



# GUI

root = tk.Tk()
root.title("Audio Steganography System")
root.geometry("650x720")
root.configure(bg="#121212")


tk.Label(root, text="🔐 Audio Steganography",
         font=("Arial", 22, "bold"),
         bg="#121212", fg="white").pack(pady=15)


frame = tk.Frame(root, bg="#121212")
frame.pack()

tk.Button(frame, text="🎤 Start", command=start_recording,
          bg="#00C853", width=15).grid(row=0, column=0, padx=5)

tk.Button(frame, text="⏹ Stop", command=stop_recording,
          bg="#D50000", width=15).grid(row=0, column=1, padx=5)


canvas = tk.Canvas(root, width=320, height=60,
                   bg="#1E1E1E", highlightthickness=0)
canvas.pack(pady=15)


tk.Button(root, text="📂 Select Audio ",
          command=browse_audio,
          bg="#2962FF", width=25).pack(pady=5)


file_label = tk.Label(root, text="No file selected",
                      bg="#121212", fg="lightgray")
file_label.pack()


tk.Label(root, text="Secret Message",
         bg="#121212", fg="white").pack()

message_entry = tk.Text(root, height=4, width=50,
                        bg="#1E1E1E", fg="white")
message_entry.pack()


tk.Label(root, text="Password",
         bg="#121212", fg="white").pack()

password_entry = tk.Entry(root, show="*",
                          width=30, bg="#1E1E1E", fg="white")
password_entry.pack()
strength_label = tk.Label(
    root,
    text="",
    bg="#121212"
)

strength_label.pack()

password_entry.bind(
    "<KeyRelease>",
    check_password_strength
)

tk.Button(root, text="🔒 Encrypt & Save",
          command=encode_button,
          bg="#AA00FF").pack(pady=10)

tk.Button(root, text="🔓 Decrypt",
          command=decode_button,
          bg="#FF6D00").pack(pady=5)


output_label = tk.Label(root, text="",
                        bg="#121212",
                        fg="#00FFAA",
                        wraplength=500)
output_label.pack(pady=20)


root.mainloop()