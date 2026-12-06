# Data dictionary

G = global within one deployment. T = tenant-owned. Columns show principal attributes, with inherited keys and constraints in [database architecture](DATABASE_ARCHITECTURE.md). All foreign IDs are UUIDs. Digests use SHA-256 bytes or validated hexadecimal encoding. Use enum checks for bounded state and kind fields, UTC times, text or typed JSON for validated metadata, integer counters with nonnegative bounds and bounded numeric scores. Secret references point outside the data store. Nullable links require explicit application policy, including detector alerts that lack a single source event.

| Entity | Ownership | Principal fields and foreign keys | Constraint |
| --- | --- | --- | --- |
| users | G | email, status | unique normalized email |
| credentials | G | user_id → users, password_hash | unique user_id |
| identities | G | user_id → users, issuer, subject | unique issuer + subject |
| sessions | G | user_id → users, token_digest, expiry, revoked_at | unique digest |
| factors | G | user_id → users, kind, encrypted_secret, last_counter | kind allowlist |
| passkeys | G | user_id → users, credential_id, public_key, sign_count | unique credential_id |
| recovery_tokens | G | user_id → users, purpose, digest, consumed_at, expires_at | unique digest |
| organizations | G | slug, status, policy_version | unique slug |
| memberships | T | user_id → users, status | unique tenant + user |
| teams | T | name | unique tenant + name |
| team_memberships | T | team_id → teams, membership_id → memberships | unique tenant + team + membership |
| invitations | T | email, digest, expires_at, inviter_id → memberships | unique digest |
| roles | T | name | unique tenant + name |
| permissions | G | code, scope | unique code |
| role_permissions | T | role_id → roles, permission_id → permissions | unique tenant + role + permission |
| member_roles | T | membership_id → memberships, role_id → roles | unique tenant + membership + role |
| assets | T | external_key, criticality, metadata | unique tenant + external_key |
| event_sources | T | name, credential_ref, schema_version | unique tenant + name |
| raw_events | T | source_id → event_sources, source_event_key, object_ref, digest | unique tenant + source + source_event_key |
| events | T | raw_id → raw_events, observed_at, received_at, category, attrs | unique tenant + raw_id |
| alerts | T | event_id → events, state, version, origin_key | unique tenant + origin_key |
| alert_assignments | T | alert_id → alerts, membership_id → memberships, ended_at | one active per alert |
| risk_assessments | T | alert_id → alerts, model_version, score, contributions | score 0–100 |
| incidents | T | state, version, lead_id → memberships | state allowlist |
| incident_alerts | T | incident_id → incidents, alert_id → alerts | unique tenant + incident + alert |
| incident_relationships | T | parent_id → incidents, related_id → incidents, kind | distinct endpoints |
| tasks | T | incident_id → incidents, assignee_id → memberships, state | state allowlist |
| notes | T | incident_id → incidents, author_id → memberships, body, version | append revision audit |
| timeline_entries | T | incident_id → incidents, event_id → events, occurred_at, origin | require origin |
| entities | T | kind, canonical_key | unique tenant + kind + canonical_key |
| edges | T | incident_id → incidents, left_id → entities, right_id → entities, kind, event_id → events | provenance required |
| evidence | T | incident_id → incidents, digest, byte_count, object_version, state, classification | positive byte_count |
| evidence_access | T | evidence_id → evidence, actor_id → memberships, outcome, request_id | append only |
| indicators | T | kind, normalized_value | unique tenant + kind + value |
| intel_sources | T | adapter_key, configuration_ref | unique tenant + adapter_key |
| reputation | T | indicator_id → indicators, source_id → intel_sources, observed_at, verdict | unique observation key |
| watchlists | T | name | unique tenant + name |
| watchlist_items | T | watchlist_id → watchlists, indicator_id → indicators | unique tenant + watchlist + indicator |
| attack_objects | G | stix_id, release, version | unique release + STIX ID + version |
| attack_mappings | T | attack_id → attack_objects, rule_version_id → rule_versions, alert_id → alerts | exactly one mapped subject |
| correlation_groups | T | algorithm_version, window_key, explain | unique tenant + algorithm + window key |
| correlation_members | T | group_id → correlation_groups, alert_id → alerts | unique tenant + group + alert |
| saved_hunts | T | owner_id → memberships, predicate, version | typed predicate only |
| rules | T | name, active_version_id → rule_versions | active version belongs to rule |
| rule_versions | T | rule_id → rules, revision, digest, state | unique tenant + rule + revision |
| rule_tests | T | rule_version_id → rule_versions, fixture_digest, outcome | immutable result |
| playbooks | T | name, active_version_id → playbook_versions | active version belongs to playbook |
| playbook_versions | T | playbook_id → playbooks, revision, digest, definition | unique tenant + playbook + revision |
| executions | T | playbook_version_id → playbook_versions, requested_by → memberships, state, mode | mode allowlist |
| execution_steps | T | execution_id → executions, step_key, state, effect_key | unique tenant + effect_key |
| approvals | T | execution_step_id → execution_steps, actor_id → memberships, expires_at, action_digest | one effective decision per request |
| integrations | T | adapter_key, secret_ref, enabled | unique tenant + adapter key |
| health_records | T | integration_id → integrations, observed_at, status | status allowlist |
| scenarios | T | revision, fixture_digest, title | immutable published revision |
| attempts | T | scenario_id → scenarios, actor_id → memberships, state | attempt scope enforced |
| scores | T | attempt_id → attempts, rubric_version, points | unique tenant + attempt + rubric |
| reports | T | incident_id → incidents, snapshot_version, state, object_ref | state allowlist |
| notifications | T | recipient_id → memberships, event_key, read_at | unique tenant + recipient + event |
| audit_events | T | actor_ref, object_ref, action, outcome, request_id, sequence | unique tenant + sequence |
| platform_audit_events | G | actor_ref, action, outcome, request_id, sequence | unique sequence |
| outbox | T | event_key, type, payload, next_attempt_at, lease_until | unique tenant + event_key |
| idempotency_keys | T | principal_ref, operation, key, request_digest, result_ref | unique tenant + principal + operation + key |
| ai_runs | T | incident_id → incidents, policy_version, input_digest, status | no provider credential or raw prompt in telemetry |
| exchange_receipts | T | evidence_id → evidence, external_ref, manifest_digest, status | unique tenant + adapter namespace + external ref |
