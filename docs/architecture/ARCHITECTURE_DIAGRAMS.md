# Architecture diagrams

## 1. System context

```mermaid
flowchart LR
  Analyst --> SOC
  Source --> SOC
  SOC --> Provider
  Trainee --> Training
  Visitor --> Demo
```

## 2. Containers

```mermaid
flowchart TD
  Gateway --> Web
  Gateway --> API
  API --> PostgreSQL
  API --> Redis
  PostgreSQL --> Worker
  Worker --> Objects
  Worker -.-> OptionalSearch
```

## 3. Components

```mermaid
flowchart TD
  Transport --> Policy
  Transport --> Application
  Application --> Policy
  Application --> Domains
  Application --> Ports
  Adapters --> Ports
```

## 4. ER overview

```mermaid
erDiagram
  users ||--o{ memberships : holds
  organizations ||--o{ memberships : scopes
  organizations ||--o{ event_sources : owns
  event_sources ||--o{ raw_events : submits
  raw_events ||--o| events : normalizes
  events o|--o{ alerts : informs
  incidents ||--o{ incident_alerts : groups
  alerts ||--o{ incident_alerts : linked
  incidents ||--o{ evidence : preserves
  incidents ||--o{ timeline_entries : records
  playbooks ||--o{ playbook_versions : versions
  playbook_versions ||--o{ executions : runs
  executions ||--o{ execution_steps : contains
  execution_steps ||--o{ approvals : requests
```

## 5. Authentication

```mermaid
sequenceDiagram
  participant Browser
  participant API
  participant Store
  Browser->>API: Credentials
  API->>Store: Rate and credential checks
  alt Denied
    API-->>Browser: Generic failure
  else Factor required
    API-->>Browser: Bound challenge
    Browser->>API: Factor proof
    API->>Store: Consume challenge and persist session
    API-->>Browser: Secure cookie
  else Policy satisfied
    API->>Store: Persist session
    API-->>Browser: Secure cookie
  end
```

## 6. Tenant boundary

```mermaid
flowchart TD
  Request --> Identity
  Identity --> Membership
  Membership --> ResourcePolicy
  ResourcePolicy --> TenantTransaction
  TenantTransaction --> RLS
  ResourcePolicy --> Denied
```

## 7. Telemetry

```mermaid
flowchart TD
  Source --> Validate
  Validate --> DurableReceipt
  Validate --> Reject
  DurableReceipt --> Normalize
  Normalize --> Dedupe
  Dedupe --> Enrich
  Enrich --> Persist
  Persist --> Detect
  Detect --> Alert
  Alert --> Notify
  Normalize --> DeadLetter
```

## 8. Alert lifecycle

```mermaid
stateDiagram-v2
  [*] --> New
  New --> Assigned
  Assigned --> Investigating
  Investigating --> Escalated
  Investigating --> Resolved
  Investigating --> FalsePositive
  Escalated --> Resolved
  Escalated --> FalsePositive
  Resolved --> Reopened
  FalsePositive --> Reopened
  Reopened --> Assigned
```

## 9. Incident lifecycle

```mermaid
stateDiagram-v2
  [*] --> Open
  Open --> Investigating
  Investigating --> Review
  Review --> Closed
  Closed --> Reopened
  Reopened --> Investigating
```

## 10. SOAR approval and execution

```mermaid
flowchart TD
  Request --> Mode
  Mode --> Simulation
  Mode --> Policy
  Policy --> Approval
  Approval --> Recheck
  Recheck --> Adapter
  Adapter --> Settlement
  Adapter --> Reconciliation
  Approval --> Cancelled
```

## 11. Environment isolation

```mermaid
flowchart TD
  LiveOrigin --> LiveApp --> LiveStores
  TrainingOrigin --> TrainingApp --> TrainingStores
  DemoOrigin --> DemoApp --> DemoStores
  LiveApp --> ApprovedProviders
```

## 12. Deployment profiles

```mermaid
flowchart TD
  Core --> RequiredStores
  Full --> Core
  Full --> OptionalServices
  Production --> Core
  Production --> TLSMonitoringBackups
```

## 13. Backup and recovery

```mermaid
flowchart TD
  Database --> RecoveryManifest
  VersionedObjects --> RecoveryManifest
  RecoveryManifest --> EncryptedBackup
  EncryptedBackup --> IsolatedRestore
  IsolatedRestore --> IntegrityChecks
  IntegrityChecks --> Reconcile
  Reconcile --> Promote
```
 
The ER diagram illustrates key paths. See [data dictionary](DATA_DICTIONARY.md) for all entities.
