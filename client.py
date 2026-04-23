import time
import threading
import win32api
import win32gui
import win32con
import win32clipboard
import ctypes
import pystray
from PIL import Image, ImageDraw
import asyncio
import websockets
import os
from dotenv import load_dotenv
from cryptography.fernet import Fernet

# Load .env variables
load_dotenv()
FERNET_KEY = os.getenv("FERNET_KEY")
if not FERNET_KEY:
    print("ERROR: FERNET_KEY not found in .env!")
    os._exit(1)

fernet = Fernet(FERNET_KEY.encode('utf-8'))

SERVER_WS_URL = "ws://127.0.0.1:8000/ws"

# Global state
last_known_text = ""
state_lock = threading.Lock()
running = True

send_queue = None
ws_loop = None

# --- Clipboard Utilities ---
def get_clipboard_text():
    try:
        win32clipboard.OpenClipboard()
        try:
            if win32clipboard.IsClipboardFormatAvailable(win32con.CF_UNICODETEXT):
                data = win32clipboard.GetClipboardData(win32con.CF_UNICODETEXT)
                return data
        finally:
            win32clipboard.CloseClipboard()
    except Exception:
        pass
    return None

def set_clipboard_text(text):
    try:
        win32clipboard.OpenClipboard()
        try:
            win32clipboard.EmptyClipboard()
            win32clipboard.SetClipboardData(win32con.CF_UNICODETEXT, text)
        finally:
            win32clipboard.CloseClipboard()
    except Exception as e:
        print(f"Error setting clipboard: {e}")

# --- Clipboard Monitor ---
WM_CLIPBOARDUPDATE = 0x031D

class ClipboardMonitor:
    def __init__(self):
        wc = win32gui.WNDCLASS()
        wc.lpfnWndProc = self._wndproc
        wc.lpszClassName = "WardropBridgeClipboardMonitor"
        wc.hInstance = win32api.GetModuleHandle(None)
        
        class_atom = win32gui.RegisterClass(wc)
        self.hwnd = win32gui.CreateWindow(
            class_atom, "WardropBridgeClipboardMonitor",
            0, 0, 0, 0, 0, 0, 0, wc.hInstance, None
        )
        
        ctypes.windll.user32.AddClipboardFormatListener(self.hwnd)
        print("Clipboard listener added.")

    def _wndproc(self, hwnd, msg, wparam, lparam):
        if msg == WM_CLIPBOARDUPDATE:
            self.on_clipboard_change()
        return win32gui.DefWindowProc(hwnd, msg, wparam, lparam)

    def on_clipboard_change(self):
        global last_known_text, send_queue, ws_loop
        text = get_clipboard_text()
        if text is None:
            return
            
        with state_lock:
            if text == last_known_text:
                return # De-duplication logic
            last_known_text = text
            
        print("Local clipboard changed. Encrypting and queuing for WebSocket...")
        
        # E2EE: Encrypt before sending
        try:
            encrypted_token = fernet.encrypt(text.encode('utf-8')).decode('utf-8')
            if ws_loop and send_queue:
                asyncio.run_coroutine_threadsafe(send_queue.put(encrypted_token), ws_loop)
        except Exception as e:
            print(f"Encryption failed: {e}")

    def run(self):
        win32gui.PumpMessages()

# --- WebSocket Thread ---
async def websocket_handler():
    global last_known_text, send_queue, ws_loop
    ws_loop = asyncio.get_running_loop()
    send_queue = asyncio.Queue()
    
    while running:
        try:
            async with websockets.connect(SERVER_WS_URL) as ws:
                print("Connected to WebSocket Server.")
                
                async def receive_messages():
                    global last_known_text
                    try:
                        while running:
                            message = await ws.recv()
                            # message is an encrypted Fernet token
                            try:
                                decrypted_text = fernet.decrypt(message.encode('utf-8')).decode('utf-8')
                                with state_lock:
                                    if decrypted_text != last_known_text:
                                        print("New remote payload found. Decrypted and updating local clipboard...")
                                        last_known_text = decrypted_text
                                        set_clipboard_text(decrypted_text)
                            except Exception as e:
                                print(f"Failed to decrypt incoming payload: {e}")
                                
                    except websockets.exceptions.ConnectionClosed:
                        pass
                
                async def send_messages():
                    try:
                        while running:
                            token_to_send = await send_queue.get()
                            await ws.send(token_to_send)
                            print("Successfully sent encrypted data via WebSocket.")
                    except websockets.exceptions.ConnectionClosed:
                        pass

                recv_task = asyncio.create_task(receive_messages())
                send_task = asyncio.create_task(send_messages())
                
                done, pending = await asyncio.wait(
                    [recv_task, send_task],
                    return_when=asyncio.FIRST_COMPLETED
                )
                
                for task in pending:
                    task.cancel()
                    
        except Exception as e:
            print(f"WebSocket connection failed, retrying in 3s... {e}")
            await asyncio.sleep(3)

def run_websocket():
    asyncio.run(websocket_handler())

# --- Tray Icon ---
def create_image():
    width = 64
    height = 64
    image = Image.new('RGB', (width, height), color=(0, 120, 215))
    dc = ImageDraw.Draw(image)
    dc.rectangle((16, 16, 48, 48), fill=(255, 255, 255))
    return image

def on_quit(icon, item):
    global running
    running = False
    icon.stop()
    os._exit(0)

def main():
    ws_thread = threading.Thread(target=run_websocket, daemon=True)
    ws_thread.start()
    
    def run_monitor():
        monitor = ClipboardMonitor()
        monitor.run()
        
    monitor_thread = threading.Thread(target=run_monitor, daemon=True)
    monitor_thread.start()
    
    icon = pystray.Icon("WardropBridge", create_image(), "Wardrop Bridge Active", menu=pystray.Menu(
        pystray.MenuItem("Quit", on_quit)
    ))
    
    print("Starting system tray icon...")
    icon.run()

if __name__ == "__main__":
    main()
