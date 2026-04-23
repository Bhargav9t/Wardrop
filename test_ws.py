import asyncio
import websockets

async def test_client(client_id):
    uri = "ws://127.0.0.1:8000/ws"
    async with websockets.connect(uri) as websocket:
        print(f"Client {client_id} connected")
        if client_id == 1:
            await asyncio.sleep(1)
            print("Client 1 sending message...")
            await websocket.send("Hello from Client 1!")
            
        else:
            message = await websocket.recv()
            print(f"Client {client_id} received: {message}")

async def main():
    # Run two clients concurrently
    await asyncio.gather(
        test_client(1),
        test_client(2)
    )

if __name__ == "__main__":
    asyncio.run(main())
