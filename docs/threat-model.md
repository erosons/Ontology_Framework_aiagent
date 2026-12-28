# Threat model

This model assumes the agent may be misled at any time, for example by hidden instructions in a document it reads.

| Threat | Response in 0.1 | What remains open |
|---|---|---|
| Agent opens data outside the task | Purpose and project checks | A task that is defined too widely |
| Agent claims another identity | Identity comes only from the signed token | A stolen token works until it expires, is revoked, or the task closes |
| Agent approves itself | Answers need a person token | An agent that controls the person's browser or token |
| Agent rewords a request to get approval | Approval is limited to exact columns | People may approve without reading |
| Agent hides a sensitive column | Every column is checked | A column with the wrong label |
| SQL injection | Agents cannot send SQL, and names are checked | None known in the supported path |
| Agent goes around the gate | Agents get no database credentials | Network rules are the operator's job |
| Data is combined from many small requests | Row limit for each request | No limit across requests yet |
| Agent repeats data in an answer | Masking before the agent sees it | Allowed data can still be repeated |
| Someone edits the record | Linked digests and an anchor | Someone who controls both the record and the anchor |
| Someone weakens the policy or ontology | Policy version in every decision | Files are not signed. Use review and branch protection |
| Table labeled wrongly | Unlabeled data is denied | Wrong labels are not detected |
| Gate is unavailable | Access stops | No high-availability design yet |

## Before real use

1. Replace the demonstration token issuer with the company's identity provider.
2. Block every other route from agents to the data.
3. Store the anchor under different administrators.
4. Add limits across requests, monitoring, and alerts.
5. Have an independent security reviewer test it.
