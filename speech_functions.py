import speech_recognition as sr
import pyttsx3
import datetime

# If True, force using Windows SAPI (win32com) as the primary TTS path.
# Enable this if pyttsx3 output is silent on your system.
FORCE_SAPI = True

# --- TTS (Text-to-Speech) Setup with diagnostics and fallbacks ---
engine = None
try:
    # Prefer pyttsx3 but allow forcing SAPI later at speak-time
    engine = pyttsx3.init('sapi5')
    voices = engine.getProperty('voices')
    print(f"TTS: pyttsx3 initialized with {len(voices)} voice(s).")
    try:
        engine.setProperty('voice', voices[0].id)
    except Exception:
        print("TTS: Could not set preferred voice index; using default.")

    # Set Properties for clear speech
    engine.setProperty('rate', 180)
    engine.setProperty('volume', 1.0)
except Exception as e:
    print("TTS: pyttsx3 initialization error:", e)
    try:
        engine = pyttsx3.init()
        print("TTS: Fallback pyttsx3 init succeeded.")
        voices = engine.getProperty('voices')
        engine.setProperty('rate', 180)
        engine.setProperty('volume', 1.0)
    except Exception as e2:
        print("TTS: Fallback init failed:", e2)
        engine = None

def speak(audio):
    """Converts the given text to speech and prints it to the console."""
    print(f"Assistant: {audio}")
    # If forcing SAPI, try win32com first (explicit and sometimes more reliable)
    if FORCE_SAPI:
        try:
            import win32com.client
            print("TTS: Using forced win32com SAPI.SpVoice.")
            speaker = win32com.client.Dispatch("SAPI.SpVoice")
            speaker.Speak(audio)
            return
        except Exception as e:
            print("TTS: win32com forced SAPI failed:", e)

    # Try primary pyttsx3 engine next
    if engine is not None:
        try:
            print("TTS: Using pyttsx3 engine.")
            engine.say(audio)
            engine.runAndWait()
            return
        except Exception as e:
            print("TTS: engine error during speak:", e)

    # Last-resort fallback: try win32com if not already tried
    try:
        import win32com.client
        print("TTS: Using fallback win32com SAPI.SpVoice.")
        speaker = win32com.client.Dispatch("SAPI.SpVoice")
        speaker.Speak(audio)
        return
    except Exception as e:
        print("TTS: win32com fallback failed:", e)

    # Final fallback: no audio available, print notice
    print("TTS: No functioning TTS engine available. Audio disabled.")

# --- STT (Speech-to-Text) Function ---
def take_command():
    """Listens to the microphone input and returns the command as a lowercase string."""
    r = sr.Recognizer()
    with sr.Microphone() as source:
        print("Listening...")
        # Adjusting sensitivity for better recognition
        r.pause_threshold = 1
        r.energy_threshold = 400 
        audio = r.listen(source)

    try:
        print("Recognizing...")    
        query = r.recognize_google(audio, language='en-in').lower()
        print(f"User said: {query}")

    except sr.UnknownValueError:
        return "Command Not Recognized"
    except sr.RequestError:
        # If no internet, still need to return something
        return "Command Not Recognized"
        
    return query

def wish_user():
    """Wishes the user good morning/afternoon/evening based on the time."""
    hour = datetime.datetime.now().hour
    if 0 <= hour < 12:
        speak("Good Morning!")
    elif 12 <= hour < 18:
        speak("Good Afternoon!")   
    else:
        speak("Good Evening!")  

    speak("I am your personal AI Assistant. How may I help you today?")


def _test_speak():
    """Simple test entrypoint for quick local diagnostics."""
    print("Running local TTS test...")
    speak("This is a test of the speech system. If you hear this, TTS works.")


if __name__ == '__main__':
    _test_speak()