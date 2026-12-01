# Metrics Scope Regression Note

During follow-up review, officer metrics for cluster-linked measures were found to scope using Cluster.district directly. Ward-level clusters can have Cluster.district=NULL while their complaint records carry the actual district, so those cluster-linked metrics could omit valid officer-scope data.

Remediation committed: officer cluster metric scoping now uses an EXISTS query against Complaint.cluster_id and Complaint.district, aligning it with complaint-backed district scope semantics. Missing scope/invalid role now raise a 403 AppError rather than an unhandled ValueError.

Commit: b156f816c3b23155ec3732227b049b8ff956d0b3

Runtime tests are still pending. Add/execute a regression case with a ward cluster whose Cluster.district is NULL but whose complaints are assigned to the officer's district before considering this fix verified.
