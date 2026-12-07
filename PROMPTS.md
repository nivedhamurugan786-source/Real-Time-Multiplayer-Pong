# Project Prompts and Iteration Notes

This file consolidates the project requests and follow-up prompts into a
reusable prompt set. It is a summary, not a verbatim transcript or a claim about
Git history.

## 1. Initial project generation

> Act as a senior full-stack engineer. Design and scaffold a server-authoritative
> real-time multiplayer Pong game using React, TypeScript, Canvas, Python,
> FastAPI, Pydantic, WebSockets, and Pytest. Separate game logic from API
> routes; create the project structure, application startup files, dependency
> manifests, environment examples, `.gitignore`, and local run instructions.
> Explain the architecture, and do not implement the complete game in this
> setup step.

## 2. Backend implementation

> Implement the backend as modular FastAPI code. Keep the game engine
> independent of FastAPI and WebSockets, validate inputs and messages, keep the
> server authoritative, and provide focused tests for the relevant behavior.

## 3. Game engine

> Implement a deterministic Pong engine and typed/Pydantic state models.
> Advance the ball at a fixed update interval; handle wall and paddle
> collisions, rebound direction, speed limits, scoring, ball reset, and a
> first-to-five game-over condition. Clamp paddle movement and reject invalid
> input. Keep the engine independent of transport code.

## 4. Room management

> Implement an asynchronous room manager with unique codes, two player seats,
> automatic side assignment, connection tracking, waiting/running states,
> disconnect and session-based reconnection, duplicate-membership protection,
> safe cleanup, and synchronization against simultaneous joins. Keep room
> management separate from game mechanics.

## 5. WebSocket communication

> Add FastAPI room endpoints and a JSON WebSocket protocol. Authenticate each
> socket against its room player/session credentials; validate join,
> paddle-move, ping, and rematch messages; broadcast authoritative state; run
> exactly one fixed-rate game loop per room; and handle disconnects and
> malformed input without crashing other clients.

## 6. Frontend

> Build a responsive React/TypeScript client with welcome, create/join, lobby,
> game, scoreboard, connection, and game-over screens. Use reusable
> components, typed protocol/state models, and Canvas rendering. Keep network
> communication and keyboard handling outside `App.tsx`; do not implement
> authoritative physics in the browser.

## 7. Multiplayer integration

> Connect the client to the FastAPI HTTP and WebSocket APIs. Support two
> separate browser sessions, paddle input, server-state rendering, live
> scoring, waiting/disconnection/reconnection states, backend-unavailable
> errors, and cleanup of sockets, listeners, and animation loops.

## 8. Debugging

> Diagnose multiplayer behavior using observed browser and server output rather
> than assumptions. Check origin/CORS mismatches, server task failures,
> disconnect notifications, transient game-state validation, and reconnection
> behavior. Reproduce the issue, fix its source, and verify it with a focused
> test or two-client run.

## 9. Testing

> Use Pytest to cover fixed-step movement, wall and paddle collisions, speed
> changes, scoring/reset/win behavior, paddle bounds, room creation/uniqueness/
> assignment/capacity, disconnect and reconnection, and WebSocket connection,
> waiting, start, paddle input, state broadcasting, invalid messages, and
> disconnection. Isolate tests, mock or inject dependencies where useful, test
> asynchronous paths and edge cases, run the full suite, and report only
> executed results.

## 10. Improvements made to generated code

- Kept simulation logic, room lifecycle, transport handling, and UI
  responsibilities in separate modules.
- Used typed models and strict protocol validation so clients cannot submit
  scores or ball coordinates.
- Added lock-protected room operations, per-room game-loop task ownership,
  connection/session checks, reconnect handling, and abandoned-room cleanup.
- Made browser state a rendering of server snapshots; added reconnect-aware
  WebSocket and keyboard hooks with lifecycle cleanup.
- Added dual-vote rematches, reset of scores/positions, winner identification,
  and cancellation of pending votes when a player disconnects.
- Fixed a transient ball-boundary validation failure that could crash the game
  loop before a goal was fully crossed; added regression coverage.
- Strengthened tests to assert that paddle input reaches both clients and that
  game state survives a player's reconnection.
