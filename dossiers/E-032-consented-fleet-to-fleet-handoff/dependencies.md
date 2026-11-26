# E-032 dependencies and reusable interface

| Dependency | Role and minimum needed at launch |
|---|---|
| [E-034](../E-034-fleet-privacy-and-sealed-boundaries/README.md) | Three-mode policy boundary, independent principals, copy inventory and latest epoch. Restrict early field use to a verified scope and approved connectors. |
| [E-053](../E-053-verifiable-origination-and-edit-history/README.md) | Versioned, independently verifiable action and consent receipts with opaque identifiers. Retain correction lineage without placing payloads in shared evidence. |
| [E-060](../E-060-human-governance-machine-execution/README.md) and [E-041](../E-041-protected-ethical-governance/README.md) | Appeals, independent incident review and right to refuse participation. Initial pilots use a named independent reviewer. |
| [E-031](../E-031-personal-fleet-reach/README.md) and [E-033](../E-033-household-circle-admission-and-guests/README.md) | Scalable enrollment and production reach. Use existing personal phones or wearables at first with separately witnessed grants. Change membership and authorization independently. |
| [E-133](../E-133-household-robot-form/README.md) | Optional physical logistics follow-through. Human or device-mediated confirmation supports the first product. |
| Two adult principals and independent evaluators | Originator and recipient must make their own choices. Keep evaluators independent of platform sales and able to verify original events with permitted evidence. |

Provide bounded inter-fleet offer, receipt, revoke, policy version, legitimacy check and independently auditable completion fields to downstream designs such as [E-042](../E-042-compiled-reasoning-method/README.md). Later and disconnected executions obtain new authority at resumed dispatch. Every dependent product must separately validate authority and clocks for its own scope.
