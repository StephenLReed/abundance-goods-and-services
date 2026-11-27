# Dependencies

| Dependency | Interface or delivery | Fallback |
|---|---|---|
| [E-141 overhead rail](../E-141-ceiling-rail-manipulators/README.md) and [E-152 room reconfiguration](../E-152-on-demand-room-reconfiguration/README.md) | Versioned rail position and protected-actuator state, room geometry, safe destination and competent site sign-off | Fixed-contact module or therapist-led service in ordinary approved rooms |
| [E-138 rehabilitation and robotic safety controls](../E-138-robot-safety-kernel/README.md) and [E-139 physical containment](../E-139-machine-state-and-manual-stop-conventions/README.md) | Independent stop/hold, scope validity, participant-controlled stop and proven recovery for both power and operating faults | Human assistance, then block contact until recommissioned |
| [E-155 household skills](../E-155-validated-household-robot-skills/README.md) | Signed version, authorization, operating scope, copy provenance and revoked-configuration enforcement | Locked commissioning configuration and explicit reapproval |
| [E-095 home care](../E-095-home-machine-primary-care/README.md) | Applicable clinician responsibility, consent and traceable referral to care | Separate contracted licensed professional or clear wellness-only scope |
| Original participant outcome evidence | Independent assessor, comparator and verified indication across settings | Limited comfort service with its own claims |
| Qualified industrial robotics | Repeatable manufacturing, traceability and independent acceptance for assemblies | Conventional cell and field staff budgeted in the base and clinical operations |

E-166 can reuse the commissioned-space and independent safety evidence interface. Fall warning, interruption and protection have different latency, incident and operating-envelope obligations.
