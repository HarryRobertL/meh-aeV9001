# ArbitraX Architecture

## System Overview

ArbitraX has three primary layers:

1. **Engine runtime layer** (`core`, `strategies`, `ai_layer`)
2. **Adapter/API layer** (`api`)
3. **Presentation layer** (`arbitrax-patricia-ui-main`)

## Component Diagram

```mermaid
flowchart TB
  subgraph FE[Frontend]
    UI[React UI]
    RQ[React Query Cache]
    WS[WebSocket Client]
  end

  subgraph BE[Backend Adapter]
    APP[FastAPI app.py]
    AUTH[Scoped Auth]
    RT[EngineRuntime]
    REPO[Persistence Repository]
  end

  subgraph ENGINE[Engine]
    CORE[EngineCore]
    PATRICIA[Patricia AI]
    STRATS[Strategy Modules]
    LOGGER[Log Event Bus]
  end

  subgraph DATA[State]
    DB[(PostgreSQL/SQLite)]
  end

  UI --> APP
  WS --> APP
  APP --> AUTH
  APP --> RT
  RT --> REPO
  REPO --> DB
  RT --> CORE
  CORE --> STRATS
  CORE --> PATRICIA
  LOGGER --> RT
  CORE --> LOGGER
  APP --> DB
  UI --> RQ
  WS --> RQ
```

## Runtime Flow

1. Engine emits structured log/event data.
2. `EngineRuntime` normalizes and persists events/trades/strategy changes.
3. FastAPI serves persisted state through REST endpoints.
4. Websocket clients consume real-time events with replay cursor support.
5. Risk policy checks can block or halt execution (kill switch/circuit breakers).
6. Request metrics and SLO calculations surface operational health.

## Production Boundaries

- **State of truth**: persistence layer, not transient process memory
- **Control plane**: authenticated API with scope-based permissions
- **Safety plane**: risk policy + incident logging + kill switch
- **Observability plane**: health/SLO/Prometheus-style metrics
