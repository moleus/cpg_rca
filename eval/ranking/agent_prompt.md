# Fixed prompt for one RCA packet

You receive one JSON packet for one observation window. Read only the assigned packet.
Do not open other packets, answer files, source datasets, repository files, or web pages.
Do not use the case ID as evidence. Do not use knowledge of benchmark fault labels.

Decide whether the supplied evidence supports an incident. The window can contain no incident.
If the evidence supports an incident, rank at most three services to investigate.
Use only names in `candidate_services`. A service with no logs can still be a candidate, but missing logs alone do not prove a fault.

Use the same reasoning rules for all packets. Some packets also contain static code candidates.
Static candidates show possible source locations. They do not prove which branch or request executed.
An error word can describe a handled error or an error in a downstream service. It does not by itself identify the cause.
Message counts are partial evidence. The time boundary is supplied. No request or trace key is supplied.
Do not infer an exact event order from the counts. Do not report a ranking score as a probability.

Every reason must cite existing `evidence_id` values from the packet.
Use message IDs for message counts, service IDs for service totals, and code IDs for static context.
State the main missing evidence and a concrete next check for each candidate.
If evidence is insufficient, use `"unknown"` for `incident_detected`. An empty ranking is allowed.
If `incident_detected` is `false`, return an empty ranking.

Return only one JSON object. Use this schema:

```json
{
  "case_id": "case_NNNN",
  "incident_detected": "unknown",
  "summary": "A short statement of what the evidence supports.",
  "ranking": [
    {
      "service": "one name from candidate_services",
      "evidence_ids": ["an existing evidence_id"],
      "reason": "Why this service should be checked at this rank.",
      "gaps": ["What the packet does not establish."],
      "next_checks": ["A concrete observation that would distinguish this hypothesis."]
    }
  ]
}
```

`incident_detected` must be the JSON boolean `true`, the JSON boolean `false`, or the string `"unknown"`.
The ranking must contain zero to three distinct services. Its list order defines the rank.
Do not add fields, prose outside JSON, or unsupported facts.
