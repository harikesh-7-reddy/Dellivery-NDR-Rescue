# Pilot discovery

## People and delay

A failed delivery starts an NDR. About 18% of COD orders fail on the first attempt. Forty operators in Gurugram dial from spreadsheets, reach roughly 35% of customers and frequently miss the next courier run. Returns cost brands ₹150–200 each. Customers need a short conversation in their own language. The desk needs an exception queue and the ability to interrupt automation. Couriers need exactly one actionable instruction. Ritu needs delivery outcomes and cost by brand. Karan needs predictable API traffic.

## Pilot boundary

Poll the unreliable feed, open a web chat, collect a valid slot, address and landmark, prepaid switch or confirmed return. Keep an event history. Ask once again after silence, then escalate. Allow voice only for explicitly authorized numbers. STOP suppresses further contact. The TMS owns courier routing and payment links. Exclude refunds, discounts, free shipping, payment collection, production WhatsApp provisioning and automatic return decisions based on silence.

## Measurement

Use comparable pilot and holdout brand cohorts by reason and city. Follow each shipment to final disposition and report unresolved cases separately. Over four weeks aim for RTO below 24% from 31%, measured as returned shipments divided by eligible shipments in the same matured cohort. Reattempt success is delivered reattempts divided by completed reattempts, target above 70%. Median first-NDR-to-confirmed-resolution should be under two hours. Track the share of first contacts within 30 minutes of attempted_at and the rate of customer replies. Timestamp posting to chat separately from reading or successful delivery.

The desk shows confirmed recovery actions as a leading indicator. The sandbox lacks a delivered-outcome feed for calculating actual RTO lift. Compare fully loaded messaging, calls, operator and infrastructure spend per verified rescue against the ₹10 review threshold. Start with observed channel counts and editable rates.

## Week one controls

Sample confirmations and courier timelines daily across languages. Check missing polls, latency, duplicate actions, invalid pincodes, handoff age and contact after STOP. Freeze affected actions if duplication or privacy incidents occur. Use confirmed outcomes, single-key retries, a persistent suppression list and controlled human recovery. A wrong reschedule requires checking the courier record before sending a correction. Never promise a remedy beyond the desk’s authority.

