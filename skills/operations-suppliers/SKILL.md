---
name: operations-suppliers
description: "Find workflow, equipment, supplier, inventory, fulfilment and staffing dependencies for business changes."
metadata:
  version: "0.1.0"
---
# Operations Suppliers

1. Trace service delivery from sourcing through fulfilment and cleanup.
2. Check capacity, skills/roles, equipment, stock, lead times, transport and fallback arrangements using source facts.
3. Propagate resource changes to other processes that use them; explain indirect impacts.
4. Flag customer-facing updates and contractual commitments when supported.
5. Return candidates, dependency paths, role owners, missing evidence and questions; do not change schedules or orders.

Output only the caller-defined structured schema; do not perform external actions.
