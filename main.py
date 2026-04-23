import socket
import asyncio
from contextlib import asynccontextmanager
from typing import List
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from zeroconf import ServiceInfo, Zeroconf

# --- Global State ---
encrypted_clipboard_data: str = ""

zeroconf: Zeroconf | None = None
service_info: ServiceInfo | None = None

class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def broadcast(self, message: str, sender: WebSocket | None = None):
        for connection in list(self.active_connections):
            if connection != sender:
                try:
                    await connection.send_text(message)
                except Exception:
                    self.disconnect(connection)

manager = ConnectionManager()

# --- Models ---
class ClipboardData(BaseModel):
    content: str

def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('10.255.255.255', 1))
        IP = s.getsockname()[0]
    except Exception:
        IP = '127.0.0.1'
    finally:
        s.close()
    return IP

# --- Lifespan Context Manager ---
@asynccontextmanager
async def lifespan(app: FastAPI):
    global zeroconf, service_info
    print("Starting up... Registering Zeroconf service.")
    
    zeroconf = Zeroconf()
    
    ip_addr = get_local_ip()
    host_name = socket.gethostname()
    if not host_name.endswith('.local.'):
        local_host_name = f"{host_name}.local."
    else:
        local_host_name = host_name
        
    service_type = "_http._tcp.local."
    service_name = f"WardropBridge.local.{service_type}"
    port = 8000
    
    try:
        addresses = [socket.inet_aton(ip_addr)]
    except socket.error:
        addresses = [socket.inet_aton('127.0.0.1')]
        
    service_info = ServiceInfo(
        type_=service_type,
        name=service_name,
        addresses=addresses,
        port=port,
        properties={'description': b'WardropBridge E2EE Clipboard Service'},
        server=local_host_name
    )
    
    try:
        zeroconf.register_service(service_info)
        print(f"Service {service_name} registered at {ip_addr}:{port}")
    except Exception as e:
        print(f"Failed to register zeroconf service: {e}")
        
    yield
    
    print("Shutting down... Unregistering Zeroconf service.")
    if zeroconf and service_info:
        try:
            zeroconf.unregister_service(service_info)
            zeroconf.close()
            print("Zeroconf service unregistered successfully.")
        except Exception as e:
            print(f"Error unregistering zeroconf service: {e}")

# --- FastAPI App ---
app = FastAPI(title="WardropBridge", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Endpoints ---
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    
    # Send current state upon connection
    global encrypted_clipboard_data
    if encrypted_clipboard_data:
        try:
            await websocket.send_text(encrypted_clipboard_data)
        except Exception:
            pass
            
    try:
        while True:
            # We receive RAW encrypted string now
            data = await websocket.receive_text()
            # Update server state
            encrypted_clipboard_data = data
            
            # Broadcast to other connected websocket clients
            await manager.broadcast(data, sender=websocket)
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as e:
        manager.disconnect(websocket)

@app.get("/clipboard", response_model=ClipboardData)
async def get_clipboard():
    global encrypted_clipboard_data
    return ClipboardData(content=encrypted_clipboard_data)

@app.post("/clipboard")
async def post_clipboard(data: ClipboardData):
    global encrypted_clipboard_data
    encrypted_clipboard_data = data.content
    
    # Broadcast to all websocket clients
    asyncio.create_task(manager.broadcast(data.content))
    
    return {"status": "success", "message": "Ciphertext stored and broadcasted."}

class AnalysisRequest(BaseModel):
    content: str

@app.post("/analyze-clipboard")
async def analyze_clipboard(req: AnalysisRequest):
    text = req.content
    
    word_count = len(text.split())
    char_count = len(text)
    
    content_type = "Plain Text"
    if text.startswith("http://") or text.startswith("https://"):
        content_type = "URL"
    elif "{" in text and "}" in text:
        content_type = "Code/JSON"
        
    analysis = {
        "summary": f"Detected {content_type} with {word_count} words and {char_count} characters.",
        "length": char_count,
        "type": content_type
    }
    
    return {"status": "success", "analysis": analysis}

@app.get("/")
async def root():
    return {"message": "WardropBridge E2EE Server is running."}
