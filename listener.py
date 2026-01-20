import speech_recognition as sr
import json
import os
import pathlib
import hashlib
import time
import subprocess
import shutil
import sys

# Path to auth file (same as main_assistant.py)
AUTH_FILE = os.path.join(pathlib.Path.home(), '.assistant_auth.json')

# How long to wait after a successful activation (seconds)
ACTIVATION_COOLDOWN = 10

# Microphone listening settings
PHRASE_TIME_LIMIT = 5


def _hash_passphrase(passphrase: str, salt: str) -> str:
    return hashlib.sha256((salt + passphrase).encode('utf-8')).hexdigest()


def load_auth():
    if not os.path.exists(AUTH_FILE):
        return None
    try:
        with open(AUTH_FILE, 'r', encoding='utf-8') as fh:
            return json.load(fh)
    except Exception:
        return None


def find_pythonw():
    pyw = shutil.which('pythonw')
    if pyw:
        return pyw
    # Try to derive from current interpreter path
    exe = sys.executable
    if exe.lower().endswith('python.exe'):
        candidate = exe[:-len('python.exe')] + 'pythonw.exe'
        if os.path.exists(candidate):
            return candidate
    return sys.executable


def launch_assistant():
    pyw = find_pythonw()
    assistant = os.path.join(os.getcwd(), 'main_assistant.py')
    try:
        # Launch assistant and tell it to wait for the user's first instruction
        subprocess.Popen([pyw, assistant, '--wait'], close_fds=True)
        print('Launched assistant.')
    except Exception as e:
        print('Failed to launch assistant:', e)


def listen_loop():
    auth = load_auth()
    if not auth:
        print('No passphrase configured. Please run main_assistant to set a passphrase.')
        return
    salt = auth.get('salt', '')
    target = auth.get('hash', '')

    r = sr.Recognizer()
    mic = sr.Microphone()
    print('Wake-listener started. Say your passphrase to launch the assistant.')

    last_activation = 0
    with mic as source:
        r.adjust_for_ambient_noise(source, duration=1)
    while True:
        try:
            with mic as source:
                audio = r.listen(source, phrase_time_limit=PHRASE_TIME_LIMIT)
            try:
                text = r.recognize_google(audio, language='en-in').strip()
                print('Heard:', text)
            except sr.UnknownValueError:
                continue
            except sr.RequestError:
                print('Speech recognition request failed.')
                time.sleep(1)
                continue

            if time.time() - last_activation < ACTIVATION_COOLDOWN:
                continue

            # Compare hashed phrase
            if _hash_passphrase(text, salt) == target:
                print('Passphrase verified. Launching assistant...')
                launch_assistant()
                last_activation = time.time()
        except KeyboardInterrupt:
            print('Listener stopped by user.')
            break
        except Exception as e:
            print('Listener error:', e)
            time.sleep(1)


if __name__ == '__main__':
    listen_loop()
