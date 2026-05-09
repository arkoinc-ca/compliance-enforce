package dsr_authorization

# decision is the shape consumed by POST /v1/policy/evaluate.
# result: "allow" | "deny"
# reasons: list of human-readable strings explaining the decision.

default decision := {"result": "deny", "reasons": ["role not authorised"]}

decision := {"result": "allow", "reasons": ["role 'dpo' is authorised to process DSRs"]} if {
    input.role == "dpo"
}
