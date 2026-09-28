# Sample outputs (template mode, no LLM key)

Generated with `LLM_DISABLED=1`. With an API key the LLM composer takes over and these become the fallback floor. Every message below passes the grounding validator.

## 1. Seed triggers at the dataset's time (2026-04-26)


## trg_001_research_digest_dentists · research_digest · vera
**Source:** template (template) · **CTA:** binary_yes_no

```
Dr. Meera, one item from JIDA Oct 2026, p.14 worth your time: 3-month fluoride varnish recall outperforms 6-month for high-risk adult caries. Multi-center Indian trial shows 38% lower caries recurrence with 3-month vs 6-month recall in adults with active decay history (n=2,100). This maps directly to your 124 high-risk adult patients. Want me to send a 3-line summary plus a patient WhatsApp draft you can forward?
```
*Rationale:* Research digest (JIDA Oct 2026, p.14) anchored on the study's own numbers and the merchant's 124 high-risk adult patients; reciprocity offer with a single yes/no ask.
*Validator:* hard=none soft=none

## trg_002_compliance_dci_radiograph · regulation_change · vera
**Source:** template (template) · **CTA:** binary_yes_no

```
Dr. Meera, compliance heads-up (Dental Council of India circular 2026-11-04): DCI revised radiograph dose limits effective 2026-12-15. Maximum dose per IOPA exposure drops from 1.5 mSv to 1.0 mSv. E-speed film passes at the new limit; D-speed does not. 233 days to go — deadline 15 Dec 2026. Want me to turn this into a quick audit checklist and SOP note for your team?
```
*Rationale:* Regulation change from Dental Council of India circular 2026-11-04 with the concrete change and deadline countdown; loss aversion (deadline) + effort externalization (checklist).
*Validator:* hard=none soft=none

## trg_003_recall_due_priya · recall_due · merchant_on_behalf
**Source:** template (template) · **CTA:** multi_choice_slot

```
Hi Priya, Dr. Meera's Dental Clinic se 🦷 Aapki 6-month cleaning due hai (12 Nov 2026). Aapke liye 2 slots rakhe hain: Wed 5 Nov, 6pm ya Thu 6 Nov, 5pm. Dono weekday evening hain, jaisa aapko pasand hai. Dental Cleaning @ ₹299. Wed ke liye 1, Thu ke liye 2 reply karein — ya apna time bata dijiye.
```
*Rationale:* Customer recall sent on the merchant's behalf: service due, real slots matching stated preference, real offer, in the customer's language.
*Validator:* hard=none soft=none

## trg_004_perf_dip_bharat · perf_dip · vera
**Source:** template (template) · **CTA:** binary_yes_no

```
Dr. Bharat, your calls are down 50% this week (baseline 12). Likely reasons: your Google profile is still unverified and there's no live offer on your listing. Want me to start your Google verification for you today?
```
*Rationale:* Performance dip on calls (50%); diagnosis from the merchant's own signals and peer benchmark; one fix, one yes/no.
*Validator:* hard=none soft=none

## trg_005_renewal_due_bharat · renewal_due · vera
**Source:** template (template) · **CTA:** binary_yes_no

```
Dr. Bharat, your Pro plan renews in 12 days (₹4,999). Over the last 30 days your listing brought 980 profile views, 4 calls and 2 leads. Calls are already down 50% this week, so a gap now would hurt more. Shall I renew it on the same plan so nothing pauses? Reply YES.
```
*Rationale:* Subscription moment with value recap from the merchant's own 30-day numbers; loss aversion; one yes.
*Validator:* hard=none soft=none

## trg_006_festival_diwali · festival_upcoming · vera
**Source:** template (template) · **CTA:** binary_yes_no

```
Lakshmi, Diwali is 188 days away (31 Oct 2026). Early, but worth planning: primary wedding/festival season — bridal package bookings 4x baseline. Your 'Haircut @ ₹99' could anchor a festive package. Want me to draft a Diwali package post now so it's ready well before the date?
```
*Rationale:* Diwali countdown computed from the date; ties to the category's seasonal beat and the merchant's live offer; early-planning ask.
*Validator:* hard=none soft=none

## trg_007_bridal_followup_kavya · wedding_package_followup · merchant_on_behalf
**Source:** template (template) · **CTA:** binary_yes_no

```
Hi Kavya 💍 Lakshmi from Studio11 Family Salon here. 196 days to your wedding — since your bridal trial on 22 Mar 2026, now's the right window to start the 30-day skin-prep program. Want me to block a Saturday slot for your first session? Reply YES.
```
*Rationale:* Bridal follow-up: countdown computed from the wedding date, continuity from the trial, next-step window, preferred day; no invented price.
*Validator:* hard=none soft=none

## trg_008_curious_ask_studio11 · curious_ask_due · vera
**Source:** template (template) · **CTA:** open_ended

```
Hi Lakshmi, quick one — which service is getting asked about most at Studio11 Family Salon this week? My guess from local searches is 'balayage near me' (+45% YoY). Tell me and I'll turn it into a Google post plus a ready WhatsApp reply for price questions.
```
*Rationale:* Curious-ask cadence: one easy question with a grounded guess from search trends; reciprocity (post + reply template) in return.
*Validator:* hard=none soft=none

## trg_009_winback_glamour · winback_eligible · vera
**Source:** template (template) · **CTA:** binary_yes_no

```
Anjali, it's been 38 days since Glamour Lounge Spa & Salon's plan lapsed. Since then calls are down 30% and 24 more customers have gone quiet. Want me to restart with a quick profile refresh this week? Reply YES.
```
*Rationale:* Win-back with the real post-expiry slippage (perf dip, lapsed customers); no guilt; one low-effort restart.
*Validator:* hard=none soft=none

## trg_010_ipl_match_delhi · ipl_match_today · vera
**Source:** template (template) · **CTA:** binary_yes_no

```
Suresh, DC vs MI at Arun Jaitley Stadium tonight, 7:30pm. Heads-up from magicpin order data, Apr 2026: Saturday IPL matches shift orders to home-watch parties; restaurant covers down 12% vs Saturday average. Today's a Sunday, so expect the same home-watch pattern — push delivery tonight rather than a dine-in match promo. Your 'Buy 1 Pizza Get 1 Free (Tue-Thu)' runs Tue-Thu only, so keep it for the next weeknight match. Want me to put up a delivery-only match-night post for tonight?
```
*Rationale:* IPL match trigger with a data-backed call from the category digest (weekend vs weeknight covers) and offer-validity awareness; one concrete setup offer.
*Validator:* hard=none soft=none

## trg_011_review_theme_late_delivery · review_theme_emerged · vera
**Source:** template (template) · **CTA:** binary_yes_no

```
Suresh, 4 reviews in the last 30 days mention delivery late, and it's rising — one says “took 50 mins for a 15 min ride”. The good news: pizza quality still earns praise (8 mentions). Want me to draft a calm public reply plus a quick fix note for your delivery team?
```
*Rationale:* Review theme 'delivery late' surfacing with count and trend; balanced with a positive theme; reply + fix offer.
*Validator:* hard=none soft=none

## trg_012_milestone_mylari · milestone_reached · vera
**Source:** template (template) · **CTA:** binary_yes_no

```
Suresh, you're at 145 Google reviews — just 5 short of 150. Guests keep praising your thali quality (22 mentions this month), so the asks will land. Want me to draft a short review request you can send to regulars this week?
```
*Rationale:* Milestone moment framed with the merchant's real numbers; goal-gradient lever; ready-to-send ask.
*Validator:* hard=none soft=none

## trg_013_corporate_thali_planning · active_planning_intent · vera
**Source:** template (template) · **CTA:** binary_confirm_cancel

```
Suresh, here's a first draft of the corporate bulk thali package — edit anything:
• Base: Weekday Lunch Thali @ ₹149
• 10+ per order: ₹135 each
• 25+ per order: ₹125 each
• 50+ per order: ₹120 each
• Orders by the previous evening; delivered in the lunch window
Reply CONFIRM and I'll turn it into a 3-line WhatsApp for office admins nearby.
```
*Rationale:* Merchant already asked what it would look like, so a ready tiered draft built from their own base price; confirm to proceed.
*Validator:* hard=none soft=none

## trg_014_seasonal_acquisition_dip_powerhouse · seasonal_perf_dip · vera
**Source:** template (template) · **CTA:** binary_yes_no

```
Karthik, views are down 30% this week — that's the expected seasonal pattern, not a problem with your listing. Category calendar: lowest acquisition window — focus on retention, not acquisition. Best use of this window is keeping your 245 members engaged. Want me to draft a summer attendance challenge for them?
```
*Rationale:* Expected seasonal dip reframed with the category calendar; shifts focus to retention of the existing member base; one retention action.
*Validator:* hard=none soft=none

## trg_015_winback_rashmi · customer_lapsed · merchant_on_behalf
**Source:** template (template) · **CTA:** binary_yes_no

```
Hi Rashmi 👋 Karthik from PowerHouse Fitness here. It's been about 8 weeks since your last session — happens to everyone, no pressure. Our '3 FREE Trial Classes' offer is live right now — an easy way to restart your weight loss goal. Want us to hold a spot for weekday evening this week? Reply YES — no commitment.
```
*Rationale:* Lapsed-customer win-back: no-shame tone, time since last visit, past goal, real live offer, preferred time; single yes.
*Validator:* hard=none soft=none

## trg_016_kids_yoga_program_drafting · active_planning_intent · vera
**Source:** template (template) · **CTA:** binary_confirm_cancel

```
Padma, here's the kids yoga summer camp outline we discussed, ready to publish:
• 4-week program
• 3 classes/week
• Age 7-12
• ₹2,499
Next I'll draft the Google post and an Insta carousel from this for Zen Yoga Studio.
Reply CONFIRM and I'll send both drafts.
```
*Rationale:* Planning intent: merchant asked what it should look like; delivered the concrete outline from the prior thread instead of re-qualifying; confirm to proceed.
*Validator:* hard=none soft=none

## trg_017_kids_yoga_trial_followup_karthik · trial_followup · merchant_on_behalf
**Source:** template (template) · **CTA:** binary_yes_no

```
Hi Sumitra, Padma from Zen Yoga Studio here 🙏 Hope Karthik enjoyed the kids yoga trial on 22 Apr 2026! The next session is Sat 3 May, 8am. Shall we keep a spot for Karthik? Reply YES.
```
*Rationale:* Trial follow-up addressed to the parent: trial date, next real session, one yes.
*Validator:* hard=none soft=none

## trg_018_supply_atorvastatin_recall · supply_alert · vera
**Source:** template (template) · **CTA:** binary_yes_no

```
Ramesh, following up on the atorvastatin recall — voluntary recall on atorvastatin batches AT2024-1102 and AT2024-1108 (MfrZ), per CDSCO alert Apr 2026. Flagged for sub-potency. No safety risk for patients beyond suboptimal LDL control. I can filter your 240 chronic-Rx customers for anyone dispensed these batches. Want me to draft the customer WhatsApp note and a replacement-pickup plan?
```
*Rationale:* Urgent recall: batch numbers, manufacturer and source-cited risk framing; ties to the merchant's chronic-Rx base; offers the complete customer workflow.
*Validator:* hard=none soft=none

## trg_019_chronic_refill_grandfather · chronic_refill_due · merchant_on_behalf
**Source:** template (template) · **CTA:** binary_confirm_cancel

```
Namaste — Apollo Health Plus Pharmacy, Malviya Nagar se. Sharma ji ki 3 regular dawaiyan (metformin, atorvastatin aur telmisartan) Tue 28 Apr tak khatam ho jayengi — 2 din baaki. Wahi dose, wahi pack ready rakh sakte hain. Aapke liye: Senior Citizen 15% OFF + Free Home Delivery > ₹499 (saved address par). Dispatch ke liye CONFIRM reply karein, ya dose mein koi badlav ho toh bata dijiye.
```
*Rationale:* Chronic refill reminder on the pharmacy's behalf: exact molecules and run-out date, the pharmacy's real offers, respectful Hindi for a senior's family; no diagnoses mentioned.
*Validator:* hard=none soft=none

## trg_020_summer_demand_shift · category_seasonal · vera
**Source:** template (template) · **CTA:** binary_yes_no

```
Ramesh, the seasonal shift is showing up: ORS demand +40%, sunscreen demand +38%, antifungal demand +45% and cold cough demand -60%. Suggested move: Move ORS + sunscreen to counter visibility; cold/cough to back shelf. Want me to draft a counter display note and a WhatsApp for your repeat customers?
```
*Rationale:* Seasonal demand shift with the real % moves and the digest's shelf action; ready drafts offered.
*Validator:* hard=none soft=none

## trg_021_unverified_gbp_sunrise · gbp_unverified · vera
**Source:** template (template) · **CTA:** binary_yes_no

```
Vikas, Sunrise Medicos is still unverified on Google — verified profiles see roughly 30% more visibility (our estimate). Verification is by postcard or phone call. Want me to walk you through it now? Takes about 5 min.
```
*Rationale:* Unverified profile: estimated uplift + verification path; effort externalization.
*Validator:* hard=none soft=none

## trg_022_cde_webinar_dentists · cde_opportunity · vera
**Source:** template (template) · **CTA:** binary_yes_no

```
Dr. Meera, CDE opportunity on Sat 2 May, 7pm: IDA Delhi: Digital impressions — 2026 state of the art. 2 CDE credits; free for IDA members; ₹500 for non-members. Speaker: Dr. R. Mehta. Want me to save the date and send you the registration details?
```
*Rationale:* CDE opportunity with exact date, credits and fee; low-effort yes to register.
*Validator:* hard=none soft=none

## trg_023_competitor_opened_dentist · competitor_opened · vera
**Source:** template (template) · **CTA:** binary_yes_no

```
Dr. Meera, Smile Studio opened 1.3 km from you on 8 Apr 2026, leading with 'Dental Cleaning @ ₹199'. That's ₹100 cheaper than yours. Don't chase the price — 5 reviews this month are positive on doctor manner (“Dr. Meera explains everything patiently”); that's the edge to lead with. Want me to draft a Google post that leads with it?
```
*Rationale:* Competitor opened nearby (name, distance, offer as given); positions on proven strength instead of a price war.
*Validator:* hard=none soft=none

## trg_024_perf_spike_zen · perf_spike · vera
**Source:** template (template) · **CTA:** binary_yes_no

```
Padma, nice — calls are up 15% this week (baseline 18). The likely driver is your kids yoga post. Want me to line up two more posts in the same style while it's working?
```
*Rationale:* Perf spike on calls with the likely driver credited; momentum lever + one yes/no.
*Validator:* hard=none soft=none

## trg_025_dormancy_glamour · dormant_with_vera · vera
**Source:** template (template) · **CTA:** binary_yes_no

```
Anjali, one quick thing worth 2 minutes: 'Walk-in available' tag on GBP boosting calls 23% in metros (magicpin internal, Apr 2026). Suggested move: add the tag to your GBP description this week. Want me to set it up for Glamour Lounge Spa & Salon? Reply YES.
```
*Rationale:* Dormant merchant re-engaged with one useful, source-cited category item instead of a nag; tiny yes.
*Validator:* hard=none soft=none

Composer stats: {'llm_ok': 0, 'llm_repaired': 0, 'llm_rejected': 0, 'template': 25, 'template_timeout': 0}

## 2. Generated triggers with placeholder payloads, at today's wall clock (one per kind)

These are what the official generator produces for 75 of 100 triggers (`payload: {placeholder: true}`).

## trg_026_research_digest_m_017_dr_rajan_denti · research_digest · vera
**Source:** template (template) · **CTA:** binary_yes_no

```
Dr. Rajan, one item from JIDA Oct 2026, p.14 worth your time: 3-month fluoride varnish recall outperforms 6-month for high-risk adult caries. Multi-center Indian trial shows 38% lower caries recurrence with 3-month vs 6-month recall in adults with active decay history (n=2,100). Want me to send a 3-line summary plus a patient WhatsApp draft you can forward?
```
*Rationale:* Research digest (JIDA Oct 2026, p.14) anchored on the study's own numbers; reciprocity offer with a single yes/no ask.
*Validator:* hard=none soft=none

## trg_031_perf_dip_m_023_sushma_salon_p · perf_dip · vera
**Source:** template (template) · **CTA:** binary_yes_no

```
Sushma, quick performance check: 2,547 profile views turned into 22 calls in the last 30 days — there's room to convert more of that traffic. Likely reasons: there's no live offer on your listing. Want me to put 'Haircut @ ₹99' live on your listing for you today?
```
*Rationale:* Performance dip on calls; diagnosis from the merchant's own signals and peer benchmark; one fix, one yes/no.
*Validator:* hard=none soft=none

## trg_036_perf_spike_m_010_sunrisepharm_p · perf_spike · vera
**Source:** template (template) · **CTA:** binary_yes_no

```
Vikas, nice — calls are up 5% this week. And you're converting well: your CTR 4.1% vs peer avg 3.8% (above). Want me to line up two more posts in the same style while it's working?
```
*Rationale:* Perf spike on calls with the likely driver credited; momentum lever + one yes/no.
*Validator:* hard=none soft=none

## trg_041_milestone_reached_m_032_mukesh_restaur · milestone_reached · vera
**Source:** template (template) · **CTA:** binary_yes_no

```
Mukesh, Pizza Spot crossed 787 profile views in the last 30 days, with 5 calls. Want me to draft a short review request you can send to regulars this week?
```
*Rationale:* Milestone moment framed with the merchant's real numbers; goal-gradient lever; ready-to-send ask.
*Validator:* hard=none soft=none

## trg_046_dormant_with_vera_m_029_anand_restaura · dormant_with_vera · vera
**Source:** template (template) · **CTA:** binary_yes_no

```
Anand, one quick thing worth 2 minutes: 'Sugar-free dessert' searches +52% YoY across Indian metros (Google Trends Apr 2026). Suggested move: add one sugar-free dessert; mark prominently on menu and GBP. Want me to set it up for Chai Point Cafe? Reply YES.
```
*Rationale:* Dormant merchant re-engaged with one useful, source-cited category item instead of a nag; tiny yes.
*Validator:* hard=none soft=none

## trg_051_review_theme_emerged_m_020_renu_salon_luc · review_theme_emerged · vera
**Source:** template (template) · **CTA:** open_ended

```
Renu, a quick one on your Google reviews — what's the one thing customers praise most at Beauty Lounge by Renu? Tell me and I'll turn it into a ready reply template so every new review gets a warm, personal answer.
```
*Rationale:* Review trigger without a specific theme: asks the merchant (low effort) and offers a reusable reply template.
*Validator:* hard=none soft=none

## trg_056_competitor_opened_m_006_southindiancaf · competitor_opened · vera
**Source:** template (template) · **CTA:** binary_yes_no

```
Suresh, quick competitive check for Indiranagar: your CTR 3.2% vs peer avg 2.5% (above). Your edge is thali quality (22 positive mentions this month) — lead with it. Want me to draft a Google post that puts it front and centre?
```
*Rationale:* Competition trigger without a named competitor: positions on the merchant's own CTR vs peers and a concrete offer; no invented rival.
*Validator:* hard=none soft=none

## trg_061_festival_upcoming_m_037_pooja_gym_bang · festival_upcoming · vera
**Source:** template (template) · **CTA:** binary_yes_no

```
Pooja, next up on your category calendar (Aug-Oct): wedding-prep + festival window — repeat clients return to shape up. A 'First Month @ ₹499' package set up early would catch it. Want me to draft the seasonal post now so it's ready to go live on time?
```
*Rationale:* Seasonal planning from the category calendar (no specific festival in the payload); early-prep ask.
*Validator:* hard=none soft=none

## trg_066_recall_due_m_008_zenyoga_gym_ch · recall_due · merchant_on_behalf
**Source:** template (template) · **CTA:** binary_yes_no

```
Hi Diya, Padma from Zen Yoga Studio here 💪 It's been 3 months since your last session. Your next session is due. First Month @ ₹499. Reply YES and we'll share available times.
```
*Rationale:* Customer recall sent on the merchant's behalf: service due, real slots matching stated preference, real offer, in the customer's language.
*Validator:* hard=none soft=none

## trg_071_customer_lapsed_soft_m_014_dr_asha_dentis · customer_lapsed · merchant_on_behalf
**Source:** template (template) · **CTA:** binary_yes_no

```
Hi Reyansh 👋 Asha Dental Care here. It's been about 3 months since your last visit — happens to everyone, no pressure. Want us to hold a slot this week? Reply YES — no commitment.
```
*Rationale:* Lapsed-customer win-back: no-shame tone, time since last visit, past goal, real live offer, preferred time; single yes.
*Validator:* hard=none soft=none

## trg_076_appointment_tomorrow_m_019_karim_salon_lu · appointment_tomorrow · merchant_on_behalf
**Source:** template (template) · **CTA:** binary_confirm_cancel

```
Hi Aditya, Karim from Karim's Salon here. Reminder: your appointment is tomorrow. Reply CONFIRM to keep it.
```
*Rationale:* Appointment reminder with the exact booked time; confirm-or-reschedule in one reply.
*Validator:* hard=none soft=none

## trg_081_chronic_refill_due_m_011_dr_sameer_dent · chronic_refill_due · merchant_on_behalf
**Source:** template (template) · **CTA:** binary_confirm_cancel

```
Hello from Bright Smile Dental, Indiranagar. Vivaan's regular medicines are due for a refill. Same dose, same pack can be kept ready. Reply CONFIRM to dispatch, or tell us if the dose has changed.
```
*Rationale:* Chronic refill reminder on the pharmacy's behalf: exact molecules and run-out date, the pharmacy's real offers, respectful Hindi for a senior's family; no diagnoses mentioned.
*Validator:* hard=none soft=none

## trg_086_trial_followup_m_038_pooja_gym_chan · trial_followup · merchant_on_behalf
**Source:** template (template) · **CTA:** binary_yes_no

```
Hi Myra, Pooja from Bend & Burn here 🙏 Hope you enjoyed the trial class! Shall we keep a spot for you in the next batch? Reply YES.
```
*Rationale:* Trial follow-up addressed to the parent: trial date, next real session, one yes.
*Validator:* hard=none soft=none

## trg_091_renewal_due_m_048_vinod_pharmaci · renewal_due · vera
**Source:** template (template) · **CTA:** binary_yes_no

```
Vinod, your trial ends in 5 days. Over the last 30 days your listing brought 5,870 profile views, 12 calls and 3 leads. Shall I move you to the full plan so nothing pauses? Reply YES.
```
*Rationale:* Subscription moment with value recap from the merchant's own 30-day numbers; loss aversion; one yes.
*Validator:* hard=none soft=none

## trg_096_curious_ask_due_m_006_southindiancaf · curious_ask_due · vera
**Source:** template (template) · **CTA:** open_ended

```
Hi Suresh, quick one — which service is getting asked about most at Mylari South Indian Cafe this week? My guess from local searches is 'match night offer' (+65% YoY). Tell me and I'll turn it into a Google post plus a ready WhatsApp reply for price questions.
```
*Rationale:* Curious-ask cadence: one easy question with a grounded guess from search trends; reciprocity (post + reply template) in return.
*Validator:* hard=none soft=none


## 3. Conversation simulation (scripts/simulate.py)

```
healthz: {'category': 5, 'merchant': 10, 'customer': 15, 'trigger': 25}

=== trg_001_research_digest_dentists  [vera] cta=binary_yes_no  scenario=engaged
VERA: Dr. Meera, one item from JIDA Oct 2026, p.14 worth your time: 3-month fluoride varnish recall outperforms 6-month for high-risk adult caries. Multi-center Indian trial shows 38% lower caries recurrence with 3-month vs 6-month recall in adults with active decay history (n=2,100). This maps directly to your 124 high-risk adult patients. Want me to send a 3-line summary plus a patient WhatsApp draft you can forward?
  (rationale: Research digest (JIDA Oct 2026, p.14) anchored on the study's own numbers and the merchant's 124 high-risk adult patients; reciprocity offer with a single yes/no ask.)
  THEM: Yes please, go ahead.
  VERA -> send: Here's the 3-line summary:
• 3-month fluoride varnish recall outperforms 6-month for high-risk adult caries
• Multi-center Indian trial shows 38% lower caries recurrence with 3-month vs 6-month recall in adults with active decay history
• Suggested action: Reassess recall interval for adults flagged high-risk in your charting

Patient WhatsApp draft:
"From Dr. Meera's Dental Clinic: new research (JIDA Oct 2026, p.14) — Multi-center Indian trial shows 38% lower caries recurrence with 3-month vs 6-month recall in adults with active decay history. If this sounds like you, reply here to book a quick check-up."

Reply CONFIRM and I'll queue it for your patient list.
  THEM: CONFIRM
  VERA -> send: Done — it's live. I'll share how it performs.

=== trg_002_compliance_dci_radiograph  [vera] cta=binary_yes_no  scenario=auto_reply
VERA: Dr. Meera, compliance heads-up (Dental Council of India circular 2026-11-04): DCI revised radiograph dose limits effective 2026-12-15. Maximum dose per IOPA exposure drops from 1.5 mSv to 1.0 mSv. E-speed film passes at the new limit; D-speed does not. 233 days to go — deadline 15 Dec 2026. Want me to turn this into a quick audit checklist and SOP note for your team?
  (rationale: Regulation change from Dental Council of India circular 2026-11-04 with the concrete change and deadline countdown; loss aversion (deadline) + effort externalization (checklist).)
  THEM: Thank you for contacting us! Our team will respond shortly.
  VERA -> send: Looks like an auto-reply 🙂 Whenever the owner sees this, just reply YES and I'll send an audit checklist and SOP note.
  THEM: Thank you for contacting us! Our team will respond shortly.
  VERA -> wait (Same auto-reply again: owner isn't at the phone. Backing off 24h.)
  THEM: Thank you for contacting us! Our team will respond shortly.
  VERA -> end (Auto-reply 3x in a row with no human response; closing to avoid spam.)

=== trg_003_recall_due_priya  [merchant_on_behalf] cta=multi_choice_slot  scenario=customer_slot
VERA: Hi Priya, Dr. Meera's Dental Clinic se 🦷 Aapki 6-month cleaning due hai (12 Nov 2026). Aapke liye 2 slots rakhe hain: Wed 5 Nov, 6pm ya Thu 6 Nov, 5pm. Dono weekday evening hain, jaisa aapko pasand hai. Dental Cleaning @ ₹299. Wed ke liye 1, Thu ke liye 2 reply karein — ya apna time bata dijiye.
  (rationale: Customer recall sent on the merchant's behalf: service due, real slots matching stated preference, real offer, in the customer's language.)
  THEM: 1
  VERA -> send: Ho gaya, Priya — Wed 5 Nov, 6pm aapke liye book hai. Milte hain! Time badalna ho toh yahin reply karein.

=== trg_004_perf_dip_bharat  [vera] cta=binary_yes_no  scenario=hostile_then_offtopic
VERA: Dr. Bharat, your calls are down 50% this week (baseline 12). Likely reasons: your Google profile is still unverified and there's no live offer on your listing. Want me to start your Google verification for you today?
  (rationale: Performance dip on calls (50%); diagnosis from the merchant's own signals and peer benchmark; one fix, one yes/no.)
  THEM: Why are you bothering me. This is useless.
  VERA -> send: Sorry for the bother — I won't message again. If you ever need a hand, just send 'Hi Vera'. 🙏
  THEM: Btw can you help me file my GST this month?
  VERA -> send: That one's outside what I can help with — your CA is the right person for it.

=== trg_005_renewal_due_bharat: NO SEND (merchant_opted_out)

=== trg_006_festival_diwali  [vera] cta=binary_yes_no  scenario=question
VERA: Lakshmi, Diwali is 188 days away (31 Oct 2026). Early, but worth planning: primary wedding/festival season — bridal package bookings 4x baseline. Your 'Haircut @ ₹99' could anchor a festive package. Want me to draft a Diwali package post now so it's ready well before the date?
  (rationale: Diwali countdown computed from the date; ties to the category's seasonal beat and the merchant's live offer; early-planning ask.)
  THEM: How much time will this take?
  VERA -> send: Just a couple of minutes from you — I do the drafting and you only approve. Shall I draft a Diwali package post?

=== trg_007_bridal_followup_kavya  [merchant_on_behalf] cta=binary_yes_no  scenario=customer_slot
VERA: Hi Kavya 💍 Lakshmi from Studio11 Family Salon here. 196 days to your wedding — since your bridal trial on 22 Mar 2026, now's the right window to start the 30-day skin-prep program. Want me to block a Saturday slot for your first session? Reply YES.
  (rationale: Bridal follow-up: countdown computed from the wedding date, continuity from the trial, next-step window, preferred day; no invented price.)
  THEM: 1
  VERA -> send: Noted — the team will confirm shortly.

=== trg_008_curious_ask_studio11  [vera] cta=open_ended  scenario=engaged
VERA: Hi Lakshmi, quick one — which service is getting asked about most at Studio11 Family Salon this week? My guess from local searches is 'balayage near me' (+45% YoY). Tell me and I'll turn it into a Google post plus a ready WhatsApp reply for price questions.
  (rationale: Curious-ask cadence: one easy question with a grounded guess from search trends; reciprocity (post + reply template) in return.)
  THEM: Yes please, go ahead.
  VERA -> send: Love it. Google post draft:
"Balayage at Studio11 Family Salon, Kapra — most-asked this week. Message us to book."

And a ready reply for price questions: "Thanks for asking! Here's our current price list — reply with a time and we'll hold a slot for you."

Reply CONFIRM and I'll publish it.
  THEM: CONFIRM
  VERA -> send: Done — it's live. I'll share how it performs.

=== trg_009_winback_glamour  [vera] cta=binary_yes_no  scenario=auto_reply
VERA: Anjali, it's been 38 days since Glamour Lounge Spa & Salon's plan lapsed. Since then calls are down 30% and 24 more customers have gone quiet. Want me to restart with a quick profile refresh this week? Reply YES.
  (rationale: Win-back with the real post-expiry slippage (perf dip, lapsed customers); no guilt; one low-effort restart.)
  THEM: Thank you for contacting us! Our team will respond shortly.
  VERA -> send: Looks like an auto-reply 🙂 Whenever the owner sees this, just reply YES and I'll restart with a profile refresh.
  THEM: Thank you for contacting us! Our team will respond shortly.
  VERA -> wait (Same auto-reply again: owner isn't at the phone. Backing off 24h.)
  THEM: Thank you for contacting us! Our team will respond shortly.
  VERA -> end (Auto-reply 3x in a row with no human response; closing to avoid spam.)

=== trg_010_ipl_match_delhi  [vera] cta=binary_yes_no  scenario=intent_transition
VERA: Suresh, DC vs MI at Arun Jaitley Stadium tonight, 7:30pm. Heads-up from magicpin order data, Apr 2026: Saturday IPL matches shift orders to home-watch parties; restaurant covers down 12% vs Saturday average. Today's a Sunday, so expect the same home-watch pattern — push delivery tonight rather than a dine-in match promo. Your 'Buy 1 Pizza Get 1 Free (Tue-Thu)' runs Tue-Thu only, so keep it for the next weeknight match. Want me to put up a delivery-only match-night post for tonight?
  (rationale: IPL match trigger with a data-backed call from the category digest (weekend vs weeknight covers) and offer-validity awareness; one concrete setup offer.)
  THEM: Hmm, tell me more
  VERA -> send: Match-night post draft:
"Watching DC vs MI at home tonight? SK Pizza Junction delivers hot and fast — order now."

Reply CONFIRM and I'll publish it.
  THEM: Ok, let's do it. What's next?
  VERA -> send: Done — it's live. I'll share how it performs.

=== trg_011_review_theme_late_delivery  [vera] cta=binary_yes_no  scenario=hostile_then_offtopic
VERA: Suresh, 4 reviews in the last 30 days mention delivery late, and it's rising — one says “took 50 mins for a 15 min ride”. The good news: pizza quality still earns praise (8 mentions). Want me to draft a calm public reply plus a quick fix note for your delivery team?
  (rationale: Review theme 'delivery late' surfacing with count and trend; balanced with a positive theme; reply + fix offer.)
  THEM: Why are you bothering me. This is useless.
  VERA -> send: Sorry for the bother — I won't message again. If you ever need a hand, just send 'Hi Vera'. 🙏
  THEM: Btw can you help me file my GST this month?
  VERA -> send: That one's outside what I can help with — your CA is the right person for it.

=== trg_012_milestone_mylari  [vera] cta=binary_yes_no  scenario=opt_out
VERA: Suresh, you're at 145 Google reviews — just 5 short of 150. Guests keep praising your thali quality (22 mentions this month), so the asks will land. Want me to draft a short review request you can send to regulars this week?
  (rationale: Milestone moment framed with the merchant's real numbers; goal-gradient lever; ready-to-send ask.)
  THEM: Not interested. Stop messaging me.
  VERA -> end (Explicit opt-out. Closing and suppressing proactive messages to them for 30 days.)

=== trg_013_corporate_thali_planning: NO SEND (merchant_opted_out)

=== trg_014_seasonal_acquisition_dip_powerhouse  [vera] cta=binary_yes_no  scenario=hinglish
VERA: Karthik, views are down 30% this week — that's the expected seasonal pattern, not a problem with your listing. Category calendar: lowest acquisition window — focus on retention, not acquisition. Best use of this window is keeping your 245 members engaged. Want me to draft a summer attendance challenge for them?
  (rationale: Expected seasonal dip reframed with the category calendar; shifts focus to retention of the existing member base; one retention action.)
  THEM: haan theek hai, kar do
  VERA -> send: Summer attendance challenge for PowerHouse Fitness:
• Keep a weekly attendance streak through the summer
• Streak-keepers get a shout-out on our Google page
• Weekly WhatsApp nudge to members who miss a week

Member announcement draft:
"Summer's here — let's keep the streak alive! Show up every week and get featured on our wall. See you at PowerHouse Fitness!"

Reply CONFIRM and I'll send it to your members.

=== trg_015_winback_rashmi  [merchant_on_behalf] cta=binary_yes_no  scenario=customer_slot
VERA: Hi Rashmi 👋 Karthik from PowerHouse Fitness here. It's been about 8 weeks since your last session — happens to everyone, no pressure. Our '3 FREE Trial Classes' offer is live right now — an easy way to restart your weight loss goal. Want us to hold a spot for weekday evening this week? Reply YES — no commitment.
  (rationale: Lapsed-customer win-back: no-shame tone, time since last visit, past goal, real live offer, preferred time; single yes.)
  THEM: 1
  VERA -> send: Noted — the team will confirm shortly.

=== trg_016_kids_yoga_program_drafting  [vera] cta=binary_confirm_cancel  scenario=auto_reply
VERA: Padma, here's the kids yoga summer camp outline we discussed, ready to publish:
• 4-week program
• 3 classes/week
• Age 7-12
• ₹2,499
Next I'll draft the Google post and an Insta carousel from this for Zen Yoga Studio.
Reply CONFIRM and I'll send both drafts.
  (rationale: Planning intent: merchant asked what it should look like; delivered the concrete outline from the prior thread instead of re-qualifying; confirm to proceed.)
  THEM: Thank you for contacting us! Our team will respond shortly.
  VERA -> send: Looks like an auto-reply 🙂 Whenever the owner sees this, just reply YES and I'll draft the Google post and Insta carousel.
  THEM: Thank you for contacting us! Our team will respond shortly.
  VERA -> wait (Same auto-reply again: owner isn't at the phone. Backing off 24h.)
  THEM: Thank you for contacting us! Our team will respond shortly.
  VERA -> end (Auto-reply 3x in a row with no human response; closing to avoid spam.)

=== trg_017_kids_yoga_trial_followup_karthik  [merchant_on_behalf] cta=binary_yes_no  scenario=customer_slot
VERA: Hi Sumitra, Padma from Zen Yoga Studio here 🙏 Hope Karthik enjoyed the kids yoga trial on 22 Apr 2026! The next session is Sat 3 May, 8am. Shall we keep a spot for Karthik? Reply YES.
  (rationale: Trial follow-up addressed to the parent: trial date, next real session, one yes.)
  THEM: 1
  VERA -> send: Done, Sumitra — Sat 3 May, 8am is booked for you. See you then! Reply here if you need to change it.

=== trg_018_supply_atorvastatin_recall  [vera] cta=binary_yes_no  scenario=hostile_then_offtopic
VERA: Ramesh, following up on the atorvastatin recall — voluntary recall on atorvastatin batches AT2024-1102 and AT2024-1108 (MfrZ), per CDSCO alert Apr 2026. Flagged for sub-potency. No safety risk for patients beyond suboptimal LDL control. I can filter your 240 chronic-Rx customers for anyone dispensed these batches. Want me to draft the customer WhatsApp note and a replacement-pickup plan?
  (rationale: Urgent recall: batch numbers, manufacturer and source-cited risk framing; ties to the merchant's chronic-Rx base; offers the complete customer workflow.)
  THEM: Why are you bothering me. This is useless.
  VERA -> send: Sorry for the bother — I won't message again. If you ever need a hand, just send 'Hi Vera'. 🙏
  THEM: Btw can you help me file my GST this month?
  VERA -> send: That one's outside what I can help with — your CA is the right person for it.

=== trg_019_chronic_refill_grandfather: NO SEND (merchant_opted_out)

=== trg_020_summer_demand_shift: NO SEND (merchant_opted_out)

=== trg_021_unverified_gbp_sunrise  [vera] cta=binary_yes_no  scenario=hinglish
VERA: Vikas, Sunrise Medicos is still unverified on Google — verified profiles see roughly 30% more visibility (our estimate). Verification is by postcard or phone call. Want me to walk you through it now? Takes about 5 min.
  (rationale: Unverified profile: estimated uplift + verification path; effort externalization.)
  THEM: haan theek hai, kar do
  VERA -> send: Here's how we'll do it:
1) Open your Google Business Profile and tap 'Get verified'
2) Pick whichever option Google offers you (postcard or phone call)
3) Send me the code when it arrives and I'll finish the rest

Reply CONFIRM when you're ready to start.

=== trg_022_cde_webinar_dentists  [vera] cta=binary_yes_no  scenario=engaged
VERA: Dr. Meera, CDE opportunity on Sat 2 May, 7pm: IDA Delhi: Digital impressions — 2026 state of the art. 2 CDE credits; free for IDA members; ₹500 for non-members. Speaker: Dr. R. Mehta. Want me to save the date and send you the registration details?
  (rationale: CDE opportunity with exact date, credits and fee; low-effort yes to register.)
  THEM: Yes please, go ahead.
  VERA -> send: Saved: IDA Delhi: Digital impressions — 2026 state of the art on Sat 2 May, 7pm. Fee: Free for IDA members; ₹500 for non-members. I'll send you a reminder the evening before. Reply CONFIRM and I'll lock it in your calendar.
  THEM: CONFIRM
  VERA -> send: Locked in — you'll get a reminder the evening before.

=== trg_023_competitor_opened_dentist  [vera] cta=binary_yes_no  scenario=auto_reply
VERA: Dr. Meera, Smile Studio opened 1.3 km from you on 8 Apr 2026, leading with 'Dental Cleaning @ ₹199'. That's ₹100 cheaper than yours. Don't chase the price — 5 reviews this month are positive on doctor manner (“Dr. Meera explains everything patiently”); that's the edge to lead with. Want me to draft a Google post that leads with it?
  (rationale: Competitor opened nearby (name, distance, offer as given); positions on proven strength instead of a price war.)
  THEM: Thank you for contacting us! Our team will respond shortly.
  VERA -> send: Looks like an auto-reply 🙂 Whenever the owner sees this, just reply YES and I'll draft a Google post leading with your strength.
  THEM: Thank you for contacting us! Our team will respond shortly.
  VERA -> wait (Same auto-reply again: owner isn't at the phone. Backing off 24h.)
  THEM: Thank you for contacting us! Our team will respond shortly.
  VERA -> end (Auto-reply 3x in a row with no human response; closing to avoid spam.)

=== trg_024_perf_spike_zen  [vera] cta=binary_yes_no  scenario=intent_transition
VERA: Padma, nice — calls are up 15% this week (baseline 18). The likely driver is your kids yoga post. Want me to line up two more posts in the same style while it's working?
  (rationale: Perf spike on calls with the likely driver credited; momentum lever + one yes/no.)
  THEM: Hmm, tell me more
  VERA -> send: Here are two posts in the same style:
Post 1: "Kids yoga at Zen Yoga Studio, Mylapore — First Month @ ₹499 is on now. Call to book your first session."
Post 2: "New here? Free Body Composition Analysis at Zen Yoga Studio. Message us to book."

Reply CONFIRM and I'll publish both.
  THEM: Ok, let's do it. What's next?
  VERA -> send: Done — it's live. I'll share how it performs.

=== trg_025_dormancy_glamour  [vera] cta=binary_yes_no  scenario=hostile_then_offtopic
VERA: Anjali, one quick thing worth 2 minutes: 'Walk-in available' tag on GBP boosting calls 23% in metros (magicpin internal, Apr 2026). Suggested move: add the tag to your GBP description this week. Want me to set it up for Glamour Lounge Spa & Salon? Reply YES.
  (rationale: Dormant merchant re-engaged with one useful, source-cited category item instead of a nag; tiny yes.)
  THEM: Why are you bothering me. This is useless.
  VERA -> send: Sorry for the bother — I won't message again. If you ever need a hand, just send 'Hi Vera'. 🙏
  THEM: Btw can you help me file my GST this month?
  VERA -> send: That one's outside what I can help with — your CA is the right person for it.

composer stats: {'llm_ok': 0, 'llm_repaired': 0, 'llm_rejected': 0, 'template': 21, 'template_timeout': 0}

```