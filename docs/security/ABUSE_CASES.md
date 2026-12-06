# Defensive abuse cases

| Scenario | Expected result | Trace |
| --- | --- | --- |
| User requests a case in another tenant through API, search, stream or export | Hidden response, no side channel data and attributed audit | T01 T02 / VT01 VT06 |
| Previously revoked session attempts privileged action | Denied before state change and active stream terminated | T03 T04 / VT02 |
| Telemetry or evidence contains active content | Restricted bytes or inert text, no browser execution | T05 T06 T09 / VT03 VT04 VT06 |
| Configured integration destination violates network policy | No outbound connection and policy event | T08 / VT05 |
| Operator approves their own restricted action or replays approval | No effect and immutable decision history | T11 T12 / VT08 |
| Demo, training or AI instruction tries to invoke live action | No live credentials, route or command tool | T17 T18 T19 / VT12 VT13 |
| Worker crashes after provider accepted an action | Reconciliation required before further dispatch | T11 / VT08 |
| Restore omits or changes a referenced evidence version | Promotion remains blocked and mismatch reported | T20 / VT14 |
