# UX and role flows

**Proposed.** Android handles emergency creation, store-and-forward, rescue and gateway sync. Responsive web handles Part A, donor and administrative work. A field worker can use both. Show a distinct local freshness indicator whenever online records are unavailable.

| Surface and role | MVP screens and actions | Full additions |
|---|---|---|
| Android, affected person | SOS without account, draft/review, request status, radio/permission controls | Own revision and withdrawal, signed scoped alerts |
| Android, participant | Active relay, compare pairing digits, relay pause, storage/retry state, delivery options with SMS consent and optional gateway-mode consent | Battery-aware modes and coverage of compatible adapters |
| Android, transport gateway | Opaque queue counts, upload attempts, last sync, return-packet queue | Anonymous eligible upload, scoped operational support |
| Android, SMS ingress phone | Opaque SMS queue counts, upload attempts, reply-map size and expiry, rate-limit counters, return-packet queue | Operator and credit status, number rotation |
| Android, rescue device | Local unlock, addressed inbox, request detail, claim and outcome, sync/conflict status | Multiple rosters over region and audited evidence sync |
| Web, field/community reporter | Area or household observation and pending review without requiring documents | Coverage surveys, identity candidate review and QR retrieval |
| Web, donor | Safe shortage list, verified collection points, quantity pledge, own status/cancel and drop-off instructions | Coarse budget guidance and aggregate impact |
| Web, association | Report review, verify need, lot inventory/expiry, record physical receipt, allocation, mission and delivery confirmation | Multi-org transfer, discrepancy and feedback review |
| Web, volunteer | Profile skills and availability, task offers, qualification eligibility, accept/decline, progress and delivery report | Supervised onboarding and teams |
| Web, coordinator and admin | Scoped incoming queue, case and mission state, stock/demand summary and conflicts, with separate enrollment/admin screens | Rich coverage and reassignment, reversible identity linking, export under grants |

## Emergency flow

```text
[Send an SOS]                           [My requests]
  What help is needed?                  Category / condition / urgency
  Where are you?                        [Use GPS] [Describe location] [Unknown]
  Other people and notes                Optional, short
  Review and store                      Reach, delivery options, radio
  [Send SOS]                            Stored on this phone
```

Open the emergency form offline without registration. Use large controls and a short default path. Prompt for location only when requested and nearby permissions only when enabling relay. Prompt for SMS permissions only when the user enables SMS delivery, stating plainly that the mobile operator and the ingress phone can see the sender number and that SMS may cost credit. GPS permission denial or timeout leads to a landmark input or explicit unknown location. Display location source, accuracy and time with manual confirmation. Preserve the draft if a permission prompt is interrupted. Choose eligible rescue coverage by provisioned region with a visible selection. Clear person details from the lock screen and nearby pairing prompt. Pair only with a short readable code and confirmation. A pause, radio failure, full queue or unprovisioned key has a specific recovery action and leaves the draft or persisted request intact.

### Status wording and display

| What happened | Example message |
|---|---|
| Created | “Stored on this phone. Waiting for a nearby participating phone.” |
| Nearby custody | “Copied to a nearby phone at 14:20. No response received yet.” |
| SMS sent | “Handed to the mobile network as a text at 14:18. This is not a confirmation.” |
| SMS operator report | “The network reports the text was delivered. Waiting for a confirmation.” |
| Gateway receipt | “A gateway queued your request. Upload is pending.” |
| Platform receipt | “The coordination platform received your report. Awaiting review.” |
| Addressed rescue action | “Rescue team reported a local claim at 14:35. Coordination confirmation pending.” |
| Platform claim / in progress | “A response team accepted the request at 14:40.” / “Response in progress. Latest update 14:45.” |
| Partial help | “Some assistance was confirmed. Your request remains open.” |
| Verified terminal | “The coordination team confirmed the outcome.” or “Withdrawal reviewed and request closed.” |
| No path / expired | “No nearby route at this time.” / “Forwarding time ended. Outcome unknown.” |

Show last credible source/time per evidence type, with clock or synchronization uncertainty. A later transport receipt cannot overwrite a response. Label the carrier (network, SMS or nearby phones) for each step. An operator delivery report never upgrades the state to a platform receipt. If the person submits a withdrawal, show “Withdrawal requested” until a signed closure arrives. Offer a retry or resubmission path with duplicate-report guidance only when appropriate. If rescue decryption is unavailable, explain that an internet-connected gateway must carry the sealed request to the platform. Show applicable local emergency contact guidance from reviewed configuration without implying coverage or dispatch.

## Online and rescue work

- **Donor.** Browse coarse verified shortages before purchase. Select a collection point and quantity, obtain the pledge and deadline, then follow drop-off instructions. Concurrent capacity change prompts a smaller pledge or another safe public offer. The donor sees pledged, received and unreceived amounts and can cancel the remainder. Collection addresses are public service points. Staff record actual receipt independently.
- **Association.** Review incoming reports with provenance. Link existing cases carefully, verify quantity/unit, choose eligible stock and expose remaining donation demand. Record lot receipt, expiry and actual counts. Reserve to a mission, request qualified volunteer, dispatch and review handoff evidence. Show pending, allocated, in transit, confirmed and residual quantities explicitly. An unsafe lot or overdue case goes to review.
- **Volunteer.** Read task and eligibility details before accepting. Show assignment completion prerequisites and last availability update. Capture proof alternatives such as a signed handoff note, which can be completed without a photo or victim phone. Display reported delivery pending review until confirmed.
- **Rescue.** Unlock locally with enrolled credentials. Separately display recipient eligibility, scope, location age, urgency as reported and known time limitations. A qualified responder can act and log a provisional claim, progress or outcome while offline. Show “Saved on this device,” “Synced for review,” or “Conflict needs review.” Access to precise data ends per credential/cache policy. The gateway screen shows only transport metadata.
- **Gateway mode.** A participant may opt in to the cluster gateway role. Show a consent screen with higher battery and radio use, a visible foreground notice, automatic rotation and an always-available stop. Show only the current role, cluster size, last inter-cluster contact and queue counts, never packet content.
- **Coordinator.** Filter by region and responsibility. Review unverified, unresolved, stale, conflicted and coverage-unknown separately. Show data source, observation time and denominators. Explain why a candidate is eligible or why stock is unavailable. Use a scoped list as the MVP field view. A private map may be added with permitted data, provider licensing and approved caching. Admin uses a separate view for credentials and policies.

## Arabic RTL and low-end devices

Use Arabic strings and RTL across core mobile and web flows. Apply locale-based layout direction on Android and document direction on the web. Use start/end layout, locale date and quantity display, directional isolation for coordinates and IDs, and labels in addition to color. Bidi behavior and text truncation are acceptance checks. Support screen readers, increased font size, accessible touch targets and narrow screens. Test offline Arabic input, manual location and code comparison. Keep rich maps, media and nonessential animation outside the MVP path. [Android language and RTL support](https://developer.android.com/training/basics/supporting-devices/languages)
