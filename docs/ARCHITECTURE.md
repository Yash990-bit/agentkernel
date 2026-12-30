# Architecture Overview: X2 Agent Runtime

## 1. Component Architecture

```mermaid
flowchart TB
    User["User / Eval Runner / k6"] --> Proxy["Nginx / Caddy Reverse Proxy"]
    Proxy --> Frontend["Frontend Trace Viewer (React + TS + Tailwind)"]
    Proxy --> API["FastAPI Control Plane"]

    subgraph Runtime["X2 Agent Runtime (Python 3.12)"]
        API --> Loop["Agent Loop Engine"]
        Loop --> Ctx["Context Manager & Notes (tiktoken)"]
        Loop --> Provider["Provider Adapter (OpenAI / Ollama / Mock)"]
        Loop --> Policy["Deterministic Policy & Taint Engine"]
        Policy --> Approval["Human Approval Gate"]
        Loop --> Registry["JSON-Schema Tool Registry"]
        Registry --> Builtin["Built-in Tools (SQL, File, Web-Fetch, Python)"]
        Registry --> MCP["Custom MCP Client (JSON-RPC)"]
    end

    Builtin --> DemoDB[("PostgreSQL 16: Demo DB (Read-Only)")]
    Builtin --> Sandbox["Ephemeral Docker Sandbox"]
    MCP --> MCPServer["mcp_demo_server"]
    Loop --> RuntimeDB[("PostgreSQL 16: Runtime Metadata DB")]

    Runtime --> OTel["OpenTelemetry Collector -> Tempo/Jaeger"]
    Runtime --> Prom["Prometheus -> Grafana"]
    Runtime --> Loki["Structlog -> Loki"]
```

---

## 2. Data-Flow & Trust Boundaries

The runtime enforces a strict separation between **Trusted** inputs (system prompts, user instructions, validated schemas) and **Untrusted** inputs (fetched web pages, external MCP tool outputs, sandbox stdout).

```mermaid
flowchart LR
    subgraph TrustedZone["TRUSTED ZONE"]
        UserPrompt["User Prompt (Provenance: TRUSTED)"]
        SysPrompt["System Prompt (Provenance: TRUSTED)"]
        PolicyGate["Deterministic Policy Gate"]
        ApprovalGate["Human Approval Gate"]
    end

    subgraph UntrustedZone["UNTRUSTED ZONE"]
        WebPage["Web-Fetch Content (Provenance: UNTRUSTED / TAINTED)"]
        MCPOut["MCP Tool Output (Provenance: UNTRUSTED / TAINTED)"]
    end

    UserPrompt --> Loop["Agent Loop & Context"]
    SysPrompt --> Loop
    WebPage -->|"Tagged [UNTRUSTED_DATA]"| Loop
    MCPOut -->|"Tagged [UNTRUSTED_DATA]"| Loop

    Loop -->|"Proposed Tool Call"| PolicyGate
    PolicyGate -->|"Tainted + High-Risk Tool"| Block["BLOCKED / Escalate"]
    PolicyGate -->|"Mutating Tool"| ApprovalGate
    PolicyGate -->|"Safe & Validated"| Exec["Tool Execution"]
    ApprovalGate -->|"Approved"| Exec
```

---

## 3. Deployment Architecture

```mermaid
flowchart TB
    subgraph DockerCompose["Docker Compose Stack"]
        Nginx["Nginx Reverse Proxy (:80/:443)"]
        Backend["FastAPI Backend (:8000)"]
        WebUI["React Frontend (:5173 / static)"]
        RuntimePG[("Postgres Runtime DB (:5432)")]
        DemoPG[("Postgres Demo DB (:5433)")]
        MCPDemo["MCP Demo Server"]
        DockerSock["Docker Engine (Sandbox Runner)"]

        subgraph Observability["Observability Stack"]
            Prom["Prometheus (:9090)"]
            Grafana["Grafana (:3000)"]
            Loki["Loki (:3100)"]
            OTel["OTel Collector (:4317)"]
            Tempo["Tempo / Jaeger (:16686)"]
        end
    end

    Nginx --> Backend
    Nginx --> WebUI
    Backend --> RuntimePG
    Backend --> DemoPG
    Backend --> MCPDemo
    Backend --> DockerSock
    Backend --> OTel
    OTel --> Tempo
    Prom --> Backend
    Grafana --> Prom
    Grafana --> Loki
    Grafana --> Tempo
```
