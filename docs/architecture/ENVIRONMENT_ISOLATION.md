# Environment isolation

| Boundary | Live | Training | Public demo |
| --- | --- | --- | --- |
| Identity | Organization members and service principals | Separate training account domain and attempt roles | Short-lived synthetic visitor sessions |
| Storage | Dedicated DB, Redis namespace/instance, object storage and encryption keys | Separate DB, queue, objects and keys with attempt isolation | Separate ephemeral synthetic storage and keys |
| Network | Ingress limited to authorized sources, allowlisted egress | Deny live endpoints and all real response egress | Public gateway only, deny live network and provider egress |
| Integration | Scoped configured secrets | Fixtures and simulation adapters | Synthetic fixtures and disabled live adapters |
| Audit | Organization/platform audit with restricted sink | Reset and score audit | Abuse telemetry, rate limits and resets |

Use separate origins and host-only cookies, isolated credentials, database roles, queue identities and network policies. Deployment ID determines mode on backend and workers. Startup refuses live credentials on non-live builds. Never import live data into public or training. Verify blocked connectivity and denied cross-environment tokens in CI and staging. Ambiguous task mode fails closed.
