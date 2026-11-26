# E-139 dependencies

| Dependency | Interface or interim route |
|---|---|
| [E-138](../E-138-robot-safety-kernel/README.md) | Independently enforced validated stop, degraded state, actual stop feedback and deliberate restart authority. Existing qualified industrial controls can supply first deployments. |
| [E-053](../E-053-verifiable-origination-and-edit-history/README.md), [E-060](../E-060-human-governance-machine-execution/README.md) | Independent reference of control role, firmware signer and outcomes. Start with evaluator-owned read-only records and human-approved revocation or reset. |
| [E-034](../E-034-fleet-privacy-and-sealed-boundaries/README.md) | Status must expose only required safety facts. Keep per-user identity or protected state within the assessed boundary. |
| [E-133](../E-133-household-robot-form/README.md) | Reachable body and active-case mass supply, with staged domestic validation. |
| Qualified component vendors, independent assessors and representative users | Validate installation changes and human recognition as different independent evidence. |

Supply verified stop topology, observable machine state, approved reset and explicit restart behavior to [E-155](../E-155-validated-household-robot-skills/README.md) and [E-233](../E-233-centrally-distributed-robot-skill-safety/README.md). Keeping a skill active never confers authority to override the physical stop.
