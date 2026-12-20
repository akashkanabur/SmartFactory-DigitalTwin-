
import asyncio
import logging

from fastapi import WebSocket


logger = logging.getLogger(__name__)


class ConnectionManager:

    def __init__(self):

        self.active_connections = set()

        self.broadcast_lock = asyncio.Lock()

    # ==========================================
    # CLIENT CONNECTION
    # ==========================================

    async def connect(self, websocket: WebSocket):

        await websocket.accept()

        self.active_connections.add(websocket)

        logger.info(
            "WebSocket connected. Active clients: %s",
            len(self.active_connections)
        )

    # ==========================================
    # CLIENT DISCONNECTION
    # ==========================================

    def disconnect(self, websocket: WebSocket):

        if websocket in self.active_connections:

            self.active_connections.discard(websocket)

            logger.info(
                "WebSocket disconnected. Active clients: %s",
                len(self.active_connections)
            )

    # ==========================================
    # CONNECTION COUNT
    # ==========================================

    @property
    def connection_count(self):

        return len(self.active_connections)

    # ==========================================
    # SEND DATA TO INDIVIDUAL CLIENT
    # ==========================================

    async def send_message(
        self,
        websocket: WebSocket,
        data
    ):

        try:

            await asyncio.wait_for(
                websocket.send_json(data),
                timeout=3.0
            )

        except Exception:

            self.disconnect(websocket)

            try:

                await asyncio.wait_for(
                    websocket.close(),
                    timeout=1.0
                )

            except Exception:

                pass

    # ==========================================
    # BROADCAST TO ALL CONNECTED CLIENTS
    # ==========================================

    async def broadcast(self, data):

        async with self.broadcast_lock:

            connections = list(
                self.active_connections
            )

            if not connections:

                return

            await asyncio.gather(
                *[
                    self.send_message(
                        connection,
                        data
                    )
                    for connection in connections
                ]
            )


manager = ConnectionManager()
