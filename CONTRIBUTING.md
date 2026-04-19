# 🤝 Contributing to NetSentryx

Thanks for checking out NetSentryx — a lightweight SOC-style network monitoring system built with FastAPI.

This project is currently in **Version 1 (Alpha)**.  
Expect rough edges, evolving architecture, and active refactoring.

---

## 🚧 Current Status

NetSentryx currently supports:

- Real-time network flow aggregation
- Alert generation engine
- Basic dashboard UI
- Log ingestion + storage
- WebSocket-based live updates (partially stable)

---

## ⚠️ Known Issues

This is still an early-stage system. Known limitations:

- Occasional instability in real-time dashboard updates
- Some inconsistency between ORM objects and API responses
- Flow aggregation timing needs refinement
- Template rendering may fail in edge cases
- No authentication layer yet
- No persistence scaling (SQLite only)

---

## 🧠 Architecture Direction (Planned)

We are actively moving toward:

- Event-driven architecture (Kafka-style internal event bus)
- Fully WebSocket-based live dashboard
- Clean separation of:
  - ingestion
  - processing
  - storage
  - UI layer
- SaaS-style observability dashboard (Datadog-lite)

---

## 🛠️ How to Contribute

### 1. Fork the repo
### 2. Create a feature branch
```bash
git checkout -b feature/your-feature-name
```