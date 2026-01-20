import wikipedia
import webbrowser
import os
import subprocess
import shutil
import pyjokes
import datetime
import glob
import pathlib
main_assistant.py
# Import our custom speech functions
from speech_functions import speak, take_command, wish_user

# Global current working directory for file operations
current_dir = os.path.expanduser("~")  # Start in home directory

# Authentication file for privileged operations
AUTH_FILE = os.path.join(pathlib.Path.home(), '.assistant_auth.json')

# Configuration flags
# When False, the assistant will not perform online searches (e.g. Wikipedia)
ALLOW_ONLINE_SEARCH = False

import ctypes
import hashlib
import json
import time
import sys


def _hash_passphrase(passphrase: str, salt: str) -> str:
    return hashlib.sha256((salt + passphrase).encode('utf-8')).hexdigest()


def set_passphrase():
    """Set or update the voice passphrase for privileged operations.

    This stores a salted SHA256 hash in the user's home directory.
    """
    speak("Please say your new passphrase now. Speak clearly.")
    p1 = take_command()
    if p1 == "Command Not Recognized":
        speak("I didn't catch that. Aborting passphrase setup.")
        return False
    speak("Please repeat the passphrase to confirm.")
    p2 = take_command()
    if p2 == "Command Not Recognized":
        speak("I didn't catch the confirmation. Aborting.")
        return False
    if p1.strip() != p2.strip():
        speak("Passphrases do not match. Try again later.")
        return False

    salt = hashlib.sha256(str(time.time()).encode('utf-8')).hexdigest()[:16]
    record = {'salt': salt, 'hash': _hash_passphrase(p1.strip(), salt)}
    try:
        with open(AUTH_FILE, 'w', encoding='utf-8') as fh:
            json.dump(record, fh)
        speak("Passphrase saved. Privileged operations now require authentication.")
        return True
    except Exception as e:
        speak(f"Error saving passphrase: {e}")
        return False


def verify_passphrase(tries: int = 3) -> bool:
    """Prompt the user to speak the passphrase and verify against stored hash."""
    if not os.path.exists(AUTH_FILE):
        speak("No passphrase is set. Please set a passphrase first.")
        return False
    try:
        with open(AUTH_FILE, 'r', encoding='utf-8') as fh:
            record = json.load(fh)
    except Exception:
        speak("Could not read authentication data.")
        return False

    salt = record.get('salt', '')
    target = record.get('hash', '')
    for attempt in range(tries):
        speak("Please say your passphrase now.")
        candidate = take_command()
        if candidate == "Command Not Recognized":
            speak("I didn't catch that.")
            continue
        if _hash_passphrase(candidate.strip(), salt) == target:
            speak("Authentication successful.")
            return True
        else:
            speak("Passphrase did not match.")
    speak("Authentication failed.")
    return False


def run_as_admin(exe_path, args=None):
    """Attempt to run an executable with elevation (Windows only)."""
    try:
        params = args if args else ''
        # ShellExecuteW returns >32 on success
        rc = ctypes.windll.shell32.ShellExecuteW(None, 'runas', exe_path, params, None, 1)
        return rc > 32
    except Exception as e:
        speak(f"Error launching as admin: {e}")
        return False


def register_startup(enable: bool = True):
    """Register or unregister the assistant to run at Windows login by creating/removing a shortcut."""
    try:
        startup = os.path.join(os.environ.get('APPDATA', ''), r'Microsoft\Windows\Start Menu\Programs\Startup')
        if not os.path.isdir(startup):
            speak("Could not find the Startup folder on this system.")
            return False
        link_path = os.path.join(startup, 'AI_Assistant.lnk')
        if enable:
            # Create a shortcut that launches the assistant using the venv python
            try:
                import win32com.client
                shell = win32com.client.Dispatch('WScript.Shell')
                shortcut = shell.CreateShortcut(link_path)
                pyexe = os.path.join(os.getcwd(), '.venv', 'Scripts', 'python.exe')
                target = pyexe if os.path.exists(pyexe) else shutil.which('python')
                shortcut.TargetPath = target
                shortcut.Arguments = f'"{os.path.join(os.getcwd(), "main_assistant.py")}"'
                shortcut.WorkingDirectory = os.getcwd()
                shortcut.IconLocation = target
                shortcut.Save()
                speak('Startup registration created.')
                return True
            except Exception as e:
                speak(f'Error creating startup shortcut: {e}')
                return False
        else:
            if os.path.exists(link_path):
                os.remove(link_path)
                speak('Startup registration removed.')
                return True
            else:
                speak('Startup registration not found.')
                return False
    except Exception as e:
        speak(f'Error managing startup registration: {e}')
        return False


def register_wake_listener(enable: bool = True):
    """Register or unregister a background wake-listener to run at user login.

    The listener runs with `pythonw.exe` (no console window) and waits for the
    configured voice passphrase to launch the full assistant.
    """
    # Automatic background wake-listener startup has been disabled.
    # This function intentionally does nothing to prevent the listener
    # from being registered to run automatically in the background.
    speak('Automatic wake-listener startup is disabled.')
    return False


def set_allow_online_search(enable: bool):
    """Enable or disable online searches (Wikipedia, other online lookups).

    This only updates the in-memory flag for now.
    """
    global ALLOW_ONLINE_SEARCH
    ALLOW_ONLINE_SEARCH = bool(enable)
    if ALLOW_ONLINE_SEARCH:
        speak("Online searches are now enabled.")
    else:
        speak("Online searches are now disabled.")
    return ALLOW_ONLINE_SEARCH


def open_file_by_name(name_or_path):
    """Open a file by absolute path or search the current project for a matching name."""
    candidate = name_or_path.strip().strip('"')
    if os.path.exists(candidate):
        try:
            os.startfile(candidate)
            speak(f"Opening {os.path.basename(candidate)}")
            return True
        except Exception:
            speak("Sorry, I couldn't open that file.")
            return False

    matches = []
    for root, dirs, files in os.walk(os.getcwd()):
        for f in files:
            if candidate.lower() in f.lower():
                matches.append(os.path.join(root, f))
                if len(matches) >= 5:
                    break
        if len(matches) >= 5:
            break

    if not matches:
        speak("I couldn't find that file in the project.")
        return False

    chosen = matches[0]
    try:
        os.startfile(chosen)
        speak(f"Opening {os.path.basename(chosen)}")
        return True
    except Exception:
        speak("Sorry, I couldn't open the file I found.")
        return False


def open_application(app_name):
    """Try to open an application by name or path.

    The function supports:
    - Absolute paths
    - Known name mappings (eg. 'vs code', 'chrome')
    - `shutil.which` lookups
    - Searching common Program Files locations
    Returns True on success, False otherwise.
    """
    name = app_name.strip().lower()
    speak(f"Opening {name}. Please wait.")

    # If it looks like a path, try opening directly
    if os.path.exists(name) or os.path.exists(app_name):
        path = name if os.path.exists(name) else app_name
        try:
            os.startfile(path)
            speak(f"Opening {os.path.basename(path)}")
            return True
        except Exception:
            speak("Sorry, I couldn't open that path.")
            return False

    # Common name mappings
    mappings = {
        'vs code': r"C:\Program Files\Microsoft VS Code\Code.exe",
        'vscode': r"C:\Program Files\Microsoft VS Code\Code.exe",
        'code': r"C:\Program Files\Microsoft VS Code\Code.exe",
        'visual studio': r"C:\Program Files\Microsoft Visual Studio\2022\Community\Common7\IDE\devenv.exe",
        'chrome': r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        'google chrome': r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        'firefox': r"C:\Program Files\Mozilla Firefox\firefox.exe",
        'edge': r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        'notepad': 'notepad.exe',
        'calculator': 'calc.exe',
        'calc': 'calc.exe',
        'cmd': 'cmd.exe',
        'command prompt': 'cmd.exe',
        'powershell': 'powershell.exe',
        'paint': 'mspaint.exe',
        'word': r"C:\Program Files\Microsoft Office\root\Office16\WINWORD.EXE",
        'excel': r"C:\Program Files\Microsoft Office\root\Office16\EXCEL.EXE",
        'outlook': r"C:\Program Files\Microsoft Office\root\Office16\OUTLOOK.EXE",
        'vlc': r"C:\Program Files\VideoLAN\VLC\vlc.exe",
        'file explorer': 'explorer.exe',
        'explorer': 'explorer.exe',
    }

    # Try mapping
    if name in mappings:
        candidate = mappings[name]
        # If it's just an exe name, try which first
        if os.path.isabs(candidate) and os.path.exists(candidate):
            try:
                os.startfile(candidate)
                speak(f"Opening {name}")
                return True
            except Exception:
                pass
        else:
            which_path = shutil.which(candidate)
            if which_path:
                try:
                    subprocess.Popen([which_path])
                    speak(f"Opening {name}")
                    return True
                except Exception:
                    pass

    # Try to find executable via shutil.which using the spoken token
    lookup = shutil.which(name)
    if lookup:
        try:
            subprocess.Popen([lookup])
            speak(f"Opening {name}")
            return True
        except Exception:
            pass

    # Search Program Files directories for likely exe
    program_dirs = [os.environ.get('ProgramFiles', ''), os.environ.get('ProgramFiles(x86)', '')]
    for prog_root in program_dirs:
        if not prog_root:
            continue
        for root, dirs, files in os.walk(prog_root):
            for f in files:
                if name.replace(' ', '') in f.lower().replace(' ', '') and f.lower().endswith('.exe'):
                    candidate = os.path.join(root, f)
                    try:
                        subprocess.Popen([candidate])
                        speak(f"Opening {name}")
                        return True
                    except Exception:
                        continue

    speak(f"I couldn't find {name}. Make sure it's installed on your system.")
    return False


def list_files(directory=None):
    """List files and folders in a directory."""
    global current_dir
    if directory is None:
        directory = current_dir
    else:
        directory = directory.strip().strip('"')
        if not os.path.isabs(directory):
            directory = os.path.join(current_dir, directory)
    
    if not os.path.exists(directory):
        speak(f"Directory {directory} does not exist.")
        return False
    
    try:
        items = os.listdir(directory)
        if not items:
            speak(f"Directory {os.path.basename(directory)} is empty.")
            return True
        
        folders = [i for i in items if os.path.isdir(os.path.join(directory, i))]
        files = [i for i in items if os.path.isfile(os.path.join(directory, i))]
        
        speak(f"In {os.path.basename(directory)}. Found {len(folders)} folders and {len(files)} files.")
        if folders:
            speak(f"Folders: {', '.join(folders[:5])}")
        if files:
            speak(f"Files: {', '.join(files[:5])}")
        
        current_dir = directory
        return True
    except Exception as e:
        speak(f"Error listing directory: {e}")
        return False


def delete_file(file_path):
    """Delete a file after asking for confirmation."""
    global current_dir
    file_path = file_path.strip().strip('"')
    if not os.path.isabs(file_path):
        file_path = os.path.join(current_dir, file_path)
    
    if not os.path.exists(file_path):
        speak(f"File {file_path} does not exist.")
        return False
    
    # Require passphrase for deletion
    if not verify_passphrase():
        return False
    speak(f"Delete {os.path.basename(file_path)}? Say yes to confirm.")
    answer = take_command()
    if 'yes' not in answer.lower() and 'yeah' not in answer.lower():
        speak("Cancelled.")
        return False
    
    try:
        os.remove(file_path)
        speak(f"Deleted {os.path.basename(file_path)}.")
        return True
    except Exception as e:
        speak(f"Error deleting file: {e}")
        return False


def copy_file(source, destination=None):
    """Copy a file to a destination."""
    global current_dir
    source = source.strip().strip('"')
    if not os.path.isabs(source):
        source = os.path.join(current_dir, source)
    
    if not os.path.exists(source):
        speak(f"Source file {source} does not exist.")
        return False
    
    if destination is None:
        speak("Where should I copy the file? Say the destination path.")
        destination = take_command()
        if destination == "Command Not Recognized":
            speak("I didn't catch the destination.")
            return False
    
    destination = destination.strip().strip('"')
    if not os.path.isabs(destination):
        destination = os.path.join(current_dir, destination)
    
    # Require passphrase for copying to protected locations
    if not verify_passphrase():
        return False
    try:
        shutil.copy2(source, destination)
        speak(f"Copied {os.path.basename(source)} to {os.path.basename(destination)}.")
        return True
    except Exception as e:
        speak(f"Error copying file: {e}")
        return False


def move_file(source, destination=None):
    """Move a file to a destination."""
    global current_dir
    source = source.strip().strip('"')
    if not os.path.isabs(source):
        source = os.path.join(current_dir, source)
    
    if not os.path.exists(source):
        speak(f"Source file {source} does not exist.")
        return False
    
    # Require passphrase for moving files
    if not verify_passphrase():
        return False
    if destination is None:
        speak("Where should I move the file? Say the destination path.")
        destination = take_command()
        if destination == "Command Not Recognized":
            speak("I didn't catch the destination.")
            return False
    
    destination = destination.strip().strip('"')
    if not os.path.isabs(destination):
        destination = os.path.join(current_dir, destination)
    
    try:
        shutil.move(source, destination)
        speak(f"Moved {os.path.basename(source)} to {os.path.basename(destination)}.")
        return True
    except Exception as e:
        speak(f"Error moving file: {e}")
        return False


def search_files(pattern):
    """Search for files matching a pattern in current directory."""
    global current_dir
    pattern = pattern.strip().strip('"')
    
    try:
        matches = []
        for item in os.listdir(current_dir):
            if pattern.lower() in item.lower():
                matches.append(item)
        
        if not matches:
            speak(f"No files found matching {pattern}.")
            return False
        
        speak(f"Found {len(matches)} files matching {pattern}.")
        for match in matches[:10]:
            speak(match)
        return True
    except Exception as e:
        speak(f"Error searching files: {e}")
        return False


def search_in_files(query):
    """Search file contents for a query within text files under the current directory."""
    global current_dir
    query = query.strip().lower()
    text_exts = {'.txt', '.py', '.md', '.json', '.csv', '.log', '.ini', '.cfg', '.html', '.htm', '.tex'}
    matches = []
    try:
        for root, dirs, files in os.walk(current_dir):
            for f in files:
                _, ext = os.path.splitext(f)
                if ext.lower() not in text_exts:
                    continue
                path = os.path.join(root, f)
                try:
                    with open(path, 'r', encoding='utf-8', errors='ignore') as fh:
                        for lineno, line in enumerate(fh, 1):
                            if query in line.lower():
                                snippet = line.strip()
                                matches.append((path, lineno, snippet))
                                if len(matches) >= 5:
                                    break
                except Exception:
                    continue
            if len(matches) >= 5:
                break
        if not matches:
            return False
        speak(f"Found {len(matches)} matches in files.")
        for path, lineno, snippet in matches:
            speak(f"In {os.path.basename(path)}, line {lineno}: {snippet[:150]}")
        return True
    except Exception as e:
        speak(f"Error searching file contents: {e}")
        return False


def file_info(file_path):
    """Get information about a file."""
    global current_dir
    file_path = file_path.strip().strip('"')
    if not os.path.isabs(file_path):
        file_path = os.path.join(current_dir, file_path)
    
    if not os.path.exists(file_path):
        speak(f"File {file_path} does not exist.")
        return False
    
    try:
        size = os.path.getsize(file_path)
        size_kb = size / 1024
        created = os.path.getctime(file_path)
        modified = os.path.getmtime(file_path)
        
        speak(f"File: {os.path.basename(file_path)}. Size: {size_kb:.1f} kilobytes.")
        return True
    except Exception as e:
        speak(f"Error getting file info: {e}")
        return False


def change_directory(directory):
    """Change the current working directory."""
    global current_dir
    directory = directory.strip().strip('"')
    
    if not os.path.isabs(directory):
        directory = os.path.join(current_dir, directory)
    
    if not os.path.exists(directory):
        speak(f"Directory {directory} does not exist.")
        return False
    
    if not os.path.isdir(directory):
        speak(f"{directory} is not a directory.")
        return False
    
    try:
        current_dir = directory
        speak(f"Changed to {os.path.basename(directory)}.")
        return True
    except Exception as e:
        speak(f"Error changing directory: {e}")
        return False

def execute_command(query):
    """Processes the user query and executes the corresponding task."""
    
    # --- Programmed Commands (Guaranteed Voice/Action) ---
    if 'wikipedia' in query:
        # Respect the online-search configuration
        if not ALLOW_ONLINE_SEARCH:
            speak("Online searches are currently disabled. To enable them, say 'enable online search'.")
            return True
        speak("Searching Wikipedia...")
        query = query.replace("wikipedia", "").strip() 
        try:
            results = wikipedia.summary(query, sentences=2)
            speak("According to Wikipedia,")
            speak(results)
        except Exception:
            speak(f"Sorry, I could not find that on Wikipedia.")
    
    elif 'open youtube' in query:
        speak("Opening YouTube...")
        webbrowser.open("https://www.youtube.com")

    elif 'the time' in query:
        strTime = datetime.datetime.now().strftime("%H:%M %p")    
        speak(f"The current time is {strTime}")

    elif 'joke' in query:
        joke = pyjokes.get_joke()
        speak(joke)

    # 5. Local App Command (MUST customize this path)
    elif 'open code' in query or 'open vs code' in query: 
        # !!! CUSTOMIZE THIS LINE !!! 
        code_path = "C:\\Program Files\\Microsoft VS Code\\Code.exe" 
        try:
            os.startfile(code_path)
            speak("Opening the specified application.")
        except FileNotFoundError:
            speak("Sorry, I could not find the application path. Please check the code.")

    elif 'open file' in query or 'open the file' in query:
        # Voice-driven file opening
        speak("Which file would you like to open? Say the full path or a file name.")
        name = take_command()
        if name == "Command Not Recognized":
            speak("I didn't catch the file name.")
        else:
            open_file_by_name(name)
    
    elif 'list' in query or 'show files' in query or 'show folder' in query:
        # List files in current or specified directory
        if 'in' in query:
            # Extract directory name
            parts = query.split('in')
            if len(parts) > 1:
                dir_name = parts[-1].strip()
                list_files(dir_name)
            else:
                list_files()
        else:
            list_files()
    
    elif 'delete' in query and 'file' in query:
        # Delete a file
        speak("Which file should I delete? Say the file name or path.")
        file_name = take_command()
        if file_name != "Command Not Recognized":
            delete_file(file_name)
    
    elif 'copy' in query and 'file' in query:
        # Copy a file
        speak("Which file should I copy? Say the file name or path.")
        source = take_command()
        if source != "Command Not Recognized":
            copy_file(source)
    
    elif 'move' in query and 'file' in query:
        # Move a file
        speak("Which file should I move? Say the file name or path.")
        source = take_command()
        if source != "Command Not Recognized":
            move_file(source)
    
    elif 'search' in query and 'file' in query:
        # Search for files
        speak("What file name or pattern should I search for?")
        pattern = take_command()
        if pattern != "Command Not Recognized":
            search_files(pattern)
    
    elif 'info' in query and 'file' in query:
        # Get file information
        speak("Which file should I get info about? Say the file name or path.")
        file_name = take_command()
        if file_name != "Command Not Recognized":
            file_info(file_name)
    
    elif 'change' in query and 'directory' in query or 'go to' in query:
        # Change directory
        speak("Which directory should I go to? Say the directory path.")
        dir_name = take_command()
        if dir_name != "Command Not Recognized":
            change_directory(dir_name)
        # Change directory
        speak("Which directory should I go to? Say the directory path.")
        dir_name = take_command()
        if dir_name != "Command Not Recognized":
            change_directory(dir_name)

    elif 'set passphrase' in query or 'set password' in query or 'set pin' in query:
        set_passphrase()

    elif 'enable startup' in query or 'register startup' in query or 'run at startup' in query:
        register_startup(True)

    elif 'disable startup' in query or 'unregister startup' in query or 'remove startup' in query:
        register_startup(False)

    elif 'enable online search' in query or 'allow online search' in query or 'enable web search' in query:
        set_allow_online_search(True)

    elif 'disable online search' in query or 'disallow online search' in query or 'turn off online search' in query:
        set_allow_online_search(False)

    elif 'is online search' in query or 'online search status' in query or 'is web search' in query:
        status = 'enabled' if ALLOW_ONLINE_SEARCH else 'disabled'
        speak(f"Online searches are currently {status}.")

    elif 'run as admin' in query or 'elevate' in query or 'run elevated' in query:
        # Try to extract app name and run it elevated
        app_phrase = query
        for prefix in ('run as admin ', 'run as administrator ', 'run elevated ', 'elevate '):
            if app_phrase.startswith(prefix):
                app_phrase = app_phrase[len(prefix):]
                break
        app_phrase = app_phrase.replace('please', '').replace('the', '').strip()
        if app_phrase:
            # resolve executable path
            exe = shutil.which(app_phrase) or app_phrase
            success = run_as_admin(exe)
            if success:
                speak(f"Launched {app_phrase} as administrator.")
            else:
                speak(f"Could not launch {app_phrase} as administrator.")
    
    elif ('open ' in query or query.strip().startswith('launch ') or 'start ' in query or query.strip().startswith('run ')) and not ('open file' in query):
        # Try interpret as opening an application
        # Extract the phrase after 'open'/'launch'/'start'/'run'
        app_phrase = query
        for prefix in ('open ', 'launch ', 'start ', 'run '):
            if app_phrase.startswith(prefix):
                app_phrase = app_phrase[len(prefix):]
                break
        app_phrase = app_phrase.replace('please', '').replace('the', '').replace('my', '').strip()
        if app_phrase:
            open_application(app_phrase)
            return True

    # --- Power Management Commands (require authentication & confirmation) ---
    elif any(k in query for k in ('shutdown', 'shut down', 'turn off', 'power off')):
        speak("Shutdown requires authentication. Please authenticate.")
        if verify_passphrase():
            speak("Are you sure you want to shut down the computer? Say yes to confirm.")
            ans = take_command()
            if ans != "Command Not Recognized" and 'yes' in ans.lower():
                speak("Shutting down now.")
                try:
                    subprocess.run(["shutdown", "/s", "/t", "0", "/f"])
                except Exception as e:
                    speak(f"Failed to initiate shutdown: {e}")
                return False
            else:
                speak("Shutdown cancelled.")
        else:
            speak("Authentication required to shutdown.")

    elif any(k in query for k in ('restart', 'reboot', 're-start')):
        speak("Restart requires authentication. Please authenticate.")
        if verify_passphrase():
            speak("Are you sure you want to restart the computer? Say yes to confirm.")
            ans = take_command()
            if ans != "Command Not Recognized" and 'yes' in ans.lower():
                speak("Restarting now.")
                try:
                    subprocess.run(["shutdown", "/r", "/t", "0", "/f"])
                except Exception as e:
                    speak(f"Failed to initiate restart: {e}")
                return False
            else:
                speak("Restart cancelled.")
        else:
            speak("Authentication required to restart.")

    elif any(k in query for k in ('sleep', 'suspend', 'hibernate')):
        speak("Sleep requires authentication. Please authenticate.")
        if verify_passphrase():
            speak("Do you want to put the computer to sleep? Say yes to confirm.")
            ans = take_command()
            if ans != "Command Not Recognized" and 'yes' in ans.lower():
                speak("Putting the computer to sleep now.")
                try:
                    # Prefer using the Windows API; may require privileges
                    ctypes.windll.powrprof.SetSuspendState(False, True, False)
                except Exception:
                    try:
                        subprocess.run("rundll32.exe powrprof.dll,SetSuspendState", shell=True)
                    except Exception as e:
                        speak(f"Failed to put system to sleep: {e}")
                return False
            else:
                speak("Sleep cancelled.")
        else:
            speak("Authentication required to sleep.")

    # 7. Exit Command
    elif 'exit' in query or 'stop' in query or 'bye' in query:
        speak("Thank you for using the AI Assistant. Goodbye!")
        return False
    
    # --- General Knowledge Search (Guaranteed Voice Response) ---
    else:
        if query != "Command Not Recognized":
            # Prefer internal searches (file names, file contents, and Wikipedia) — do not open the browser
            speak(f"Searching locally for {query}.")
            found = False
            # 1. Try file name search
            try:
                found = search_files(query)
            except Exception:
                found = False
            # 2. Try searching file contents if no file name match
            if not found:
                found = search_in_files(query)
            # 3. Try Wikipedia if still not found
            if not found:
                speak("Searching Wikipedia internally...")
                try:
                    results = wikipedia.summary(query, sentences=2)
                    speak("According to Wikipedia,")
                    speak(results)
                    found = True
                except Exception:
                    found = False
            if not found:
                speak("I couldn't find anything locally or on Wikipedia. I won't open the browser without your permission. Would you like me to save this query or perform an online search?")
            
    return True 


def main():
    """The main entry point for the assistant."""
    # If started by the wake-listener, wait for a user instruction first
    if '--wait' in sys.argv:
        speak('Assistant ready. Say a command when you are ready.')
        running = True
        # Wait for the first command before entering the regular loop
        cmd = take_command()
        if cmd != 'Command Not Recognized':
            running = execute_command(cmd)
    else:
        wish_user()
        running = True

    while running:
        command = take_command()
        if command != "Command Not Recognized":
            running = execute_command(command)

# Start the assistant when the script is run
if __name__ == "__main__":
    main()