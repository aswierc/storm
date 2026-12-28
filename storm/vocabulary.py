"""Workshop vocabulary shared by the model, documentation, and renderers."""
KINDS = {
    "actor": ("Actor", "#fff3a7"), "command": ("Command", "#b6ddff"),
    "aggregate": ("Aggregate", "#ffed88"), "invariant": ("Invariant", "#fff4c0"),
    "event": ("Domain Event", "#ffbf7e"), "policy": ("Policy", "#dfc4ff"),
    "read-model": ("Read Model", "#b2edc7"), "external": ("External System", "#f7b7cc"),
    "context": ("Bounded Context", "#bce6e6"), "term": ("Term", "#e0e9fb"),
    "requirement": ("Requirement", "#fafafa"), "decision": ("Decision", "#d0e7dc"),
    "hotspot": ("Hot Spot", "#ff9aab"),
}
STAGES = {
    "domain-discovery": ("Domain Discovery", "discovery"),
    "big-picture": ("Big Picture", "big-picture"),
    "process-level": ("Process Level", "process"),
    "design-level": ("Design Level", "design"),
    "context-mapping": ("Context Mapping", "context"),
}
VIEWS = {
    "overview": "Overview", "discovery": "Discovery", "big-picture": "Big Picture",
    "process": "Process", "design": "Design", "context": "Context",
}
STATUS = {
    "confirmed": "Confirmed", "proposed": "Proposed", "open": "Open",
    "disputed": "Disputed", "resolved": "Resolved", "superseded": "Superseded",
}

HANDLED_BY = "handled-by"
