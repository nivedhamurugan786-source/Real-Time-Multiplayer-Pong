# Real-Time Multiplayer Pong

A two-player Pong game with authoritative simulation on a FastAPI server and a
React/TypeScript client. Players create or join a room, move their paddles in
real time, and compete to five points. The server owns the game state; browsers
only send input and render the state they receive.

## Features

- Two-player rooms with six-character room codes and automatic player-side
  assignment.
- Server-authoritative ball physics, paddle movement, collision handling,
  scoring, and first-to-five game completion.
- Fixed-rate game updates and real-time WebSocket state broadcasts.
- Waiting-room, connection, opponent-disconnection, and game-over screens.
- Reconnection using room-scoped player and session credentials.
- Rematches that start only after both connected players agree.
- Canvas rendering, live scoreboard, and keyboard paddle controls.

## Technology stack

| Area | Technologies |
| --- | --- |
| Frontend | React 18, TypeScript, Vite, HTML Canvas, CSS |
| Backend | Python, FastAPI, Pydantic |
| Realtime communication | JSON over WebSockets |
| Backend tests | Pytest, FastAPI/Starlette `TestClient` |

## Architecture

The backend is the source of truth. Clients cannot send ball coordinates,
scores, or game outcomes.

- **Frontend (`frontend/src/`)** presents the screens, captures keyboard
  commands, sends them over WebSockets, and renders server snapshots on Canvas.
- **HTTP API (`backend/app/api/routes/rooms.py`)** creates rooms and reserves
  player seats.
- **WebSocket API (`backend/app/api/routes/websocket.py`)** authenticates
  reserved player sessions, validates messages, forwards paddle input,
  broadcasts state, and manages one game loop per active room.
- **Game engine (`backend/app/game/`)** contains framework-independent Pong
  state and deterministic fixed-step physics.
- **Room manager (`backend/app/rooms/`)** synchronizes room membership, player
  connections, reconnects, and per-room game state.
- **Configuration (`backend/app/core/`)** reads backend settings and CORS
  configuration.

### Project structure

```text
.
├── backend/
│   ├── .env.example
│   ├── requirements.txt
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py
│   │   ├── core/
│   │   │   ├── __init__.py
│   │   │   └── config.py
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   ├── schemas.py
│   │   │   └── routes/
│   │   │       ├── __init__.py
│   │   │       ├── health.py
│   │   │       ├── rooms.py
│   │   │       └── websocket.py
│   │   ├── game/
│   │   │   ├── __init__.py
│   │   │   ├── models.py
│   │   │   ├── game_engine.py
│   │   │   └── engine.py
│   │   └── rooms/
│   │       ├── __init__.py
│   │       ├── room_manager.py
│   │       └── manager.py
│   └── tests/
│       ├── test_api_websocket.py
│       ├── test_game_engine.py
│       ├── test_health.py
│       └── test_room_manager.py
├── frontend/
│   ├── .env.example
│   ├── index.html
│   ├── package.json
│   ├── package-lock.json
│   ├── tsconfig.json
│   ├── vite.config.ts
│   └── src/
│       ├── components/
│       │   ├── AlertMessage.tsx
│       │   ├── Button.tsx
│       │   ├── ConnectionBadge.tsx
│       │   ├── GameOverScreen.tsx
│       │   ├── GameScreen.tsx
│       │   ├── PongCanvas.tsx
│       │   ├── Scoreboard.tsx
│       │   ├── WaitingRoom.tsx
│       │   └── WelcomeScreen.tsx
│       ├── hooks/
│       │   ├── usePaddleControls.ts
│       │   └── useRoomSocket.ts
│       ├── services/
│       │   ├── api.ts
│       │   └── websocket.ts
│       ├── types/
│       │   ├── env.d.ts
│       │   ├── game.ts
│       │   ├── room.ts
│       │   └── websocket.ts
│       ├── App.tsx
│       ├── main.tsx
│       └── styles.css
├── .gitignore
├── PROMPTS.md
└── README.md
```

## Installation and local setup

Prerequisites: Python 3.11 or newer, Node.js/npm, and PowerShell on Windows.
Run the backend and frontend in separate terminals.

### Backend

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python -m uvicorn app.main:app --reload
```

The API is available at `http://127.0.0.1:8000`. The health endpoint is
`http://127.0.0.1:8000/health`; FastAPI's development docs are at
`http://127.0.0.1:8000/docs`.

If PowerShell prevents virtual-environment activation, run commands directly
with `.\.venv\Scripts\python.exe`.

### Frontend

In another terminal:

```powershell
cd frontend
Copy-Item .env.example .env
npm install
npm run dev
```

Open the Vite URL, normally `http://localhost:5173`. The default backend CORS
origin is configured for this exact frontend origin. If you use a different
host or port, update `FRONTEND_ORIGIN` to match it.

## Environment variables

| Variable | File | Purpose | Example |
| --- | --- | --- | --- |
| `APP_NAME` | `backend/.env` | FastAPI application name | `Multiplayer Pong API` |
| `FRONTEND_ORIGIN` | `backend/.env` | Allowed browser origin for CORS | `http://localhost:5173` |
| `VITE_API_BASE_URL` | `frontend/.env` | HTTP and WebSocket backend base URL | `http://127.0.0.1:8000` |

Start from the provided `.env.example` files. Keep local `.env` files and
session credentials private.

## Create and join a room

1. Start both applications and open `http://localhost:5173` in a browser.
2. Select **Create a room**. The first player receives a six-character room
   code and waits in the lobby.
3. Open the same frontend URL in another browser session (for example, a
   separate browser profile or private window).
4. Enter the room code and select **Join room**. The match begins when both
   players have connected their WebSockets.
5. Move with **W/S** or the **Up/Down arrow keys**. The scoreboard updates from
   server state. The first player to five points wins.
6. After the match, both players can select **Play again**. A new match starts
   only after both players request a rematch.

## WebSocket communication flow

Room creation and seat reservation use `POST /rooms` and
`POST /rooms/{room_code}/join`. Their responses include `player_id` and
`session_id`; the latter is required for reconnection and must be kept private.

Connect to `/ws/{room_code}` and send the join message first:

```json
{"type":"join","player_id":"...","session_id":"..."}
```

After joining, clients can send:

```json
{"type":"paddle_move","direction":-1}
{"type":"paddle_move","direction":1}
{"type":"paddle_move","direction":0}
{"type":"ping"}
{"type":"rematch"}
```

`direction` is `-1` for up, `1` for down, and `0` to stop. The server chooses
which paddle to move from the authenticated player connection.

Server messages include:

- `room_joined`: the authenticated player and room status.
- `waiting`: the room is waiting for an opponent, or a rematch vote is pending.
- `game_started`: both players are connected; includes the initial state.
- `game_state`: authoritative game snapshot, sent at the server's fixed update
  rate.
- `player_disconnected`: the opponent disconnected; the seat can be reclaimed
  with its original session credentials during the reconnect grace period.
- `game_over`: final score and game state.
- `error`: invalid or unavailable operation.
- `pong`: response to `ping`.

Unexpected message formats receive an error and the connection is closed with
WebSocket policy code `1008`.

## Testing

Run the complete backend suite from `backend/`:

```powershell
python -m pytest
```

Or, without activating the virtual environment:

```powershell
.\.venv\Scripts\python.exe -m pytest
```

The tests cover engine movement, collisions, scoring and win conditions; room
creation, capacity, disconnect/reconnect and cleanup; and WebSocket joining,
state broadcasts, paddle input, invalid messages and client disconnection.

Build the frontend with:

```powershell
cd frontend
npm run build
```

## Known limitations

- Rooms, player sessions, and game state are held in memory. A backend restart
  loses active matches; multiple worker processes are not supported without
  shared state and cross-process coordination.
- This is a local-development project, not a production deployment. Use secure
  transport (HTTPS/WSS) and protect session credentials before exposing it
  publicly.
- There is no persistent player account, match history, or matchmaking queue.
- The backend test suite uses Starlette's `TestClient` with `httpx`; the
  installed Starlette version currently emits a deprecation warning for that
  combination. It does not fail the tests.
