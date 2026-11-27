# Dependencies

| Dependency | Delivery | Independent fallback |
|---|---|---|
| [E-090 wearable sensing](../E-090-clinical-wearable-sensing/README.md) | Bound version, observable signal quality, time, sensor location and indication-appropriate reference matching | Local fixed cue or bounded non-stage dawn |
| [E-028 ambient routines](../E-028-ambient-ai-routine-across-life/README.md), [E-176 adaptive scenes](../E-176-adaptive-home-scenes-and-preferences/README.md) and [E-273 scoped preferences](../E-273-selective-home-preference-controls/README.md) | Per-sleeper schedule, user override, active permission, local storage and current guest settings | Resident-set alarm and independent confirmation on shared-room conflicts |
| [E-150 machine-ready rooms](../E-150-machine-ready-building-infrastructure/README.md) | Versioned local light, audible or temperature channels with timestamped confirmation of actual first change | Portable alarm and plain observable cue |
| [E-166 prospective sensing and evidence](../E-166-older-adult-fall-prediction-and-intervention/README.md) | Original opportunity, held-out reference, observed response and delay instead of inferred outcomes | Manually synchronized study equipment and participant-level audit |
| Independent study services | Blinded pre-cue EEG and required additional reference signals, validity of the morning outcome measure and attrition accounting | Independently verified scheduling without a stage or morning performance claim |
| Qualified industry robotics | Test and traceability for sealed sensing components and room hubs | Existing contract manufacturing and lot sampling |

The room service can reuse timing and preference interfaces for different home routines. The adhered sensor's wake decision neither requires transdermal delivery nor establishes that other biometrics or therapeutic decisions are valid.
