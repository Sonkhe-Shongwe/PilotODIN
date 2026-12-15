# PilotODIN | Interim security reporting guidance

12 December 2026. Development-only interim guidance prepared within the owner-approved documentation assurance exercise. It does not certify the product, establish a supported release, authorise vulnerability testing on another person's device or change any existing engineering, privacy or approval boundaries.

## Supported scope

PilotODIN is under development. There is no certified installer or production release under the current acceptance state. The [official scorecard](docs/PROJECT_STATUS_CURRENT.md#p4-engineering-scorecard) and [live state](CONTINUATION_STATE.json) control the current release disposition.

## Reporting a suspected vulnerability

Please avoid public disclosure of exploit details, credentials, real project data, database contents, local machine paths, tokens or other personal information. Use GitHub private vulnerability reporting if the feature is available and enabled for this repository, or a private communication channel already established with the repository owner. The feature's activation and a monitored private contact have not been independently confirmed here. No new email address, reporting service, response-time commitment or bug bounty is established by this document. If no private channel is available, withhold sensitive details rather than publish them in an issue.

A useful minimal report includes the affected commit/version, affected feature, observed behavior, potential impact and safe reproduction steps using disposable synthetic data. Redact logs and remove secrets or personal data; do not upload a real dataset or raw owner-device log. Do not attempt unauthorised access, mutate original data or disable protective controls.

## Handling and disclosure

Proposed owner-managed process: acknowledge privately when possible, establish the exact affected scope, preserve evidence with minimal sensitive content, determine whether mitigation or a scoped correction is warranted, verify the correction against the actual affected boundary and coordinate disclosure with the owner and reporter. This is interim guidance, not a promised service level. Follow the existing [phase policy](docs/PHASE_FOCUS_AND_CLOSURE_POLICY_2026-10-28.md), [engineering authority](docs/PILOTODIN_STANDING_HOSTED_ENGINEERING_AUTHORITY_2026-12-06.md) and recorded owner holds; no independent test, deployment or release authority is granted.

Outstanding governance decision: confirm the private intake route, responsible maintainer and disclosure expectations before describing them as operational. No reporting feature was enabled or repository visibility changed by this documentation update.
