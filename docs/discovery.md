# Discovery note: NDR rescue pilot

**To:** Ritu Malhotra (Operations), Karan (TMS), Fatima (NDR desk). **Date:** 25 December 2026

Thank you for the kick-off call. This is what we understood, what we will build, and what we need from you. An NDR is a failed delivery. An RTO is a parcel sent back to the brand.

## The main point: reply rate decides this pilot

Cutting RTO from 31% to 24% means saving about **23%** of the parcels now returned.

- In your 300 sample chats, 279 customers reply, and 183 of those end in a booked fix (**66%**).
- If 70% of fixes are then delivered (your target), each reply saves 0.66 x 0.70 = **46%** of a parcel.
- So about **49% of customers must reply** (23 / 46). Your desk reaches about 35% today. At 35%, RTO falls only to about 26%.

**This is a best case.** The samples are tidy chats, not live traffic. The 70% is a goal, not a result. The sum also assumes every failed parcel would otherwise be returned, and that our rescues come on top of the desk's.

## Users and today's process

- **Customers** need a quick fix in their own language.
- **The NDR desk** (40 people) needs one screen with every chat, and a way to step in.
- **Ritu and finance** need the number of parcels rescued, and the cost of each.
- **Couriers and brands** need one correct booking, and no promises about money.

Today the desk phones customers from a spreadsheet, usually after the courier has marked the parcel for return. Each return costs the brand ₹150 to ₹200.

## What the data shows (2,000 failed deliveries)

- **1,015 are already on attempt 2.** For these, we may have only one chance left.
- **176 of the 462 address failures say only "Pincode mismatch".** We ask for the house number, landmark and pincode, and check the pincode before saving.
- **613 have no preferred language.** We guess from the city, then follow the customer.
- **902 failed between 9 pm and 8 am.** Sandbox times may not be real, but the quiet-hours question below is.

## Scope

**In:** chat in English, Hinglish, Hindi and Tamil; new day and slot; address fix; switch to prepaid; confirmed return; STOP; one reminder, then the desk; a console with takeover and metrics.

**Out:** discounts, refunds or any compensation; changes after a booking (the desk does these); disputes such as "nobody came" (the desk does these).

**Not solved yet:** the app creates a private chat link for each customer. It does not send that link by WhatsApp or SMS. The pilot needs a channel before it can reach anyone.

## Success measures

| Measure | Target | Week 1 check |
|---|---|---|
| RTO rate, pilot brands | 31% to below 24% | Daily, against a baseline we agree first |
| Re-attempt success | Above 70% | Needs final delivery results from the TMS |
| Median time to resolve | Under 2 hours | Console |
| First message | Within 30 minutes of failure | Console |
| Reply rate | About 49% (our estimate) | By brand and language |
| Cost per rescued parcel | Under ₹10 | AI cost is in the console; add channel fees |
| Desk takeovers; double bookings | Not set; zero | Console |

## Where the sources do not agree

| What we found | What we did |
|---|---|
| **18% of COD parcels fail first time, but RTO is 31%.** Returns should not exceed failures, so these seem to count different groups. | Asked below. Until then, 31% is not a safe baseline. |
| **STOP.** The brief and call say never message again. The sample chats expect one confirmation. | We send one confirmation, then nothing, ever. |
| **Speed.** The brief wants a message within 30 minutes. On the call: "We don't spam." Nobody gave quiet hours. | No quiet hours are built in. A message could go out at 3 am. |

## Assumptions

- If a customer says "I never ordered this", we ask once whether someone at home did. If they insist, we book the return.
- One reminder goes out after 45 minutes of silence. The desk takes over 45 minutes after that.
- The AI sees messages only after names, phone numbers, addresses and pincodes are masked. It never writes to customers.

## Risks

| Risk | What we do |
|---|---|
| Too few replies | Track from day 1. Test channel, timing and first message |
| Double booking when the TMS fails | Save first, use one fixed key per booking, read back if unsure |
| Hindi or Tamil sounds wrong | No native speaker has checked it yet. We ask Fatima's team to |
| Privacy law (DPDP Act 2023) | Names, original addresses and chat text are set to be erased after 30 days. Legal must agree the period, the consent wording and how a customer asks for deletion |

## Questions for you

| # | Question | Who |
|---|---|---|
| 1 | Which orders does 18% count, and which does 31%? All COD, failed parcels, or pilot brands only? | Ritu |
| 2 | Which channel sends the first message, from whose number, and who pays? | Ritu |
| 3 | What are the quiet hours? Does the 30-minute clock pause overnight? | Ritu, Legal |
| 4 | How many attempts before a parcel is returned? Can a return be stopped once marked? | Karan |
| 5 | Can we get final delivery results, to measure RTO and re-attempt success? | Karan |
| 6 | Does STOP cover one brand or all brands? Is one confirmation acceptable? | Legal |
| 7 | How fast can the desk pick up a chat, and during which hours? | Fatima |
| 8 | Which brands are in the pilot, and who runs it after day 5? | Ritu |

**Please answer 1, 2 and 3 first.** Without them we cannot set a baseline or message real customers.
