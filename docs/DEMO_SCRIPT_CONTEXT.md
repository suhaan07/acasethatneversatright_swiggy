# Context for writing the Mom Mode demo video script

**Who this is for:** Claude, in a new session, helping our team write the script for the prototype walkthrough video. Read all of it before drafting. It covers the competition rules, the idea, what the prototype really does (screen by screen, with the exact on-screen text), what is live vs simulated, and the happy path to record.

**Your job:** write a voice-over + shot-by-shot script for a short screen recording of the web prototype. Every claim in the script must match what the prototype actually shows (section 6). Do not invent features. Where we still need data (survey numbers, team name), leave a clear `[PLACEHOLDER]`.

Other repo files worth opening if needed: `docs/COMPETITION_PLAYBOOK.md` (official rules, copied from the competition page), `docs/Mom_Mode_Swiggy_FFT2.pdf` (the idea brief, wins on any conflict), `docs/swiggy-tools.md` (Swiggy MCP tools and what they return), `prototype/app.html` (the whole front end).

---

## 1. The competition

**Swiggy Food for Thought Challenge 2.0**, a national student case competition.

| Milestone | Date |
|---|---|
| Submission deadline | **22 Dec 2026** |
| Round 1 results | 31 Dec 2026 |
| National finale (finalists present to Swiggy leadership) | 15 Jan 2027 |

**Problem statement:** *"What should Swiggy build next for India's college students?"* Identify an unmet student need, validate it on campus, and propose a solution that delivers value to students and creates a sustainable business opportunity for Swiggy. It must link clearly to Swiggy's core ecosystem (food ordering and delivery, dining out, delivery experience, student affordability and loyalty, campus occasions, AI-led solutions for any of these).

**The submission must answer four questions:**
1. Why should Swiggy solve this problem?
2. How does the solution create value for students?
3. How can it create measurable business impact?
4. How can it realistically be piloted and scaled?

**Judging:**

| Part | Weight | Judged on |
|---|---|---|
| Business case (up to 5 slides) | 70% | Insight, solution quality, business impact, feasibility, scalability. Primary campus research is required. |
| **Prototype video (this script)** | **30%** | How well the team turns the solution into a working experience, shows the core user journey, and uses the available Swiggy MCP capabilities |

**What the video must show (official wording):**
- **Problem-Solution Fit:** how the prototype addresses the problem in the business case.
- **Core User Journey:** how the user interacts with the solution from start to finish.
- **Swiggy MCP Usage:** use the available Swiggy MCP capabilities wherever relevant.
- **Feasibility:** show the core functionality or experience. A production-ready app is not required.
- "The prototype should bring the proposed business case to life. It is not a separate idea."
- Format: a short video walkthrough that clearly shows the key use case and user journey. No length limit is given; **aim for about 2.5–3 minutes**.

**Confidentiality:** nothing may be published publicly without Swiggy's approval. The video goes up as an **unlisted** link only. The repo stays private.

**Prizes:** winner ₹1,50,000 + pre-placement interview with Swiggy; runner-up ₹50,000. The 2025 edition had 2,600+ submissions, so the video has to be clear and memorable fast.

---

## 2. The idea: Mom Mode

> When a student falls sick in a hostel, nobody looks after them. Mom Mode makes Swiggy do what a mom would: feed you the right food, get your medicines, and remember things for you.

**The problem (from the brief):**
- When you're sick on campus, you don't know which nearby food is safe and gentle to order.
- You can't get medicines easily: often no pharmacy on campus, and walking out while sick is hard.
- Nobody reminds you to eat on time or take your medicines.

**The solution, three parts:**
1. **"What should I eat?"** Turn on Mom Mode, tap what's wrong (fever, cold, stomach upset, sore throat). The feed switches to gentle comfort food nearby: khichdi, dal-rice, curd rice, soups, idli. Restaurants can opt in to **Mild Prep** (less oil, less spice, no deep fry).
2. **"Get my medicines."** Upload a photo of the prescription; OCR reads it; the student confirms; a licensed pharmacist approves Rx medicines; medicines arrive with the food.
3. **"Remember for me."** A 3-day recovery meal plan and meal-linked medicine reminders. Safety net: fever for 3+ days → doctor / campus hospital, not more food. *(Part 3 is NOT built in the prototype except the safety card; see section 8.)*

**The campus twist (our strongest point):** Instamart already delivers medicines and essentials in big cities, but **at the IIT Kharagpur campus address Instamart returns zero products** (verified live through the Swiggy MCP). Mom Mode is the reason for Swiggy to close that gap on campuses.

**Why Swiggy should care:** loyalty at a key moment (people remember who looked after them when sick); bigger baskets (food + medicine + essentials in one order); new supply (Mild Prep badge for restaurants, a digital channel for campus pharmacies).

**Metrics we pitch:** orders placed in Mom Mode; repeat orders in the 30 days after a sick episode; prescription-to-delivery time; share of combined food + medicine orders.

**Scaling:** a campus launch kit (1 partner pharmacy + 5–10 Mild Prep restaurants + 1 campus ambassador). Mild Prep is just a menu tag, and the prototype shows it can be tagged automatically from menu names via the Food MCP across many restaurants.

---

## 3. Rules the script must follow (safety and wording)

These come from the brief and are non-negotiable:
- Say **"comfort food"**, never "healing food" or anything that claims food treats illness.
- **Never recommend a medicine or diagnose.** The app only reads what the doctor wrote. On-screen: "We never suggest medicines", "Apne mann se dawai nahi, beta".
- **Rx medicines need a licensed pharmacist**, who checks the prescription before dispatch.
- **Prescriptions are kept only for that order** and deleted after reading.
- **Simulated parts must be called simulated** in the voice-over or be visibly labelled (they are labelled on screen).
- The safety net matters: show "3+ din se bukhaar? … pehle doctor" (fever 3+ days → doctor first).
- Medicine facts shown in the app come **as-is from an Indian medicine database**, not generated by AI. That's a deliberate safety choice; it's worth one line in the script.
- Don't call the medicine catalogue Swiggy's real catalogue. Swiggy's MCP has no medicine tools; the catalogue is labelled "SIMULATED CATALOGUE".

---

## 4. Tone and language

- The prototype looks and feels like the real Swiggy app (purple Food home, lavender Instamart, Swiggy-style cards and animations). Judges should think "haan yaar, this could ship".
- Mom Mode's personality is a nostalgic Indian mom, in **Hinglish**, warm and funny, never cringe. Gen-Z, but still Swiggy.
- The colour theme is **"haldi-doodh"** (turmeric yellow header, cream body, maroon and gold saree-border accents), chosen to stand for *maa ki mamta*. Mom's voice uses a handwriting font (Kalam) and types itself out in a speech bubble.
- The voice-over can mix English with a few Hindi lines the screen already shows. Keep it clear for a national, English-first judging panel.

---

## 5. Running the prototype (for recording)

- Start the backend from the repo root: `python -m uvicorn backend.server:app --port 8000`
- **Live mode** (real Swiggy MCP data): `http://localhost:8000/app.html`. Top chip reads **"Concept prototype · Swiggy-inspired · LIVE · Swiggy MCP"**. Delivery address: the saved campus address **IITKGP (LBS Hall, IIT Kharagpur)**.
- **Mock mode** (no Swiggy calls; backup if the network or rate limit fails): add `?mock=1`. Chip reads **"MOCK DATA"**, address **"Hostel, Hall 4, Room 212"**, sample restaurants (Annapurna Bhojanalaya, Madras Cafe, Soup Story…), emoji instead of food photos. The prescription reader and medicine search still run for real in mock mode (they're our own backend, not Swiggy).
- Add `&nosplash` to skip the splash screen during retakes.
- **Swiggy rate limits:** unpublished and strict. Click through the whole journey once before recording so results are cached (cache lasts 6 h); don't restart the backend between the warm-up and the recording. If locked out, wait ~15 min or use mock mode.
- **Prescription reading:** first read after starting the backend takes ~90 s (the OCR model loads); later reads ~11 s. **Do one warm-up upload before recording.** Use the made-up specimen prescriptions in `backend/rx/samples/` (each is printed "SPECIMEN · NOT A REAL PRESCRIPTION"). Never show a real patient's prescription.
- Gemini (the 3rd OCR tier) only runs if `GEMINI_API_KEY` is set in `.env`; without it the app uses docTR's reading and says so on screen.

---

## 6. What the prototype does, screen by screen

### 6.1 Splash
Orange screen, a drawn location pin, then white "Food you 🧡, on time." with a 🛵. About 3 seconds.

### 6.2 Normal Swiggy Food home (purple)
- Header: address **"IITKGP"**, a **MOM MODE** toggle pill (a little mom-face knob that nudges now and then), profile button.
- Service tabs: Food, Instamart, Dineout, Scenes. Search bar with a rotating hint ("Search for 'Momos'"), VEG toggle.
- Category tabs: All, Offers, Street Hits, Gourmet, Under ₹250 (an underline slides between them).
- Deal banner "60% OFF UP TO ₹120" with a live countdown.
- "Top picks for you" (live: e.g. Domino's Pizza, 4.7★), "What's on your mind?" circles with real dish photos (Biryani, Pizza, Burger, North Indian…), promo carousel ("STUDENT EXCLUSIVE 20% OFF up to ₹80 · Pocket money? Saved!"), Filter/Sort chips, restaurant list. Scrolling slides in a compact white header.
- Point for the script: this is the normal student feed full of biryani and pizza. Not what you want with a fever.

### 6.3 Turning on Mom Mode (the hero moment)
Tap the **MOM MODE** toggle. An illustrated mom (saree pallu streaming like a cape, bun with gajra, bindi, holding a steel bowl of khichdi with steam) **flies from the top of the screen toward the camera and past it**, growing as she comes, with sparkles and light streaks, while a warm turmeric wash spreads behind her. The screen lands in Mom Mode and her speech bubble types: **"Aa gayi main. Ab bolo, kya hua?"**

Turning it off plays the flight in reverse and shows the toast "Khana time pe khana, haan? 🧡".

### 6.4 Mom Mode home (haldi-doodh theme)
Top to bottom:
1. **Mom's speech bubble** with a rotating nag line (changes every 7 s). The lines: "Aur dekho phone. Pet dard toh hoga hi." · "Maine kaha tha jacket le ke jaana." · "Raat ke 3 baje Maggi? Haan, tabhi." · "Garam paani piya? Jhooth mat bolna." · "Pehle khana, phir dawai. Khaali pet nahi." · "AC thoda kam karo, beta." · "Doctor ne jo bola wahi karna. Google nahi." · "Mujhe pata tha. Mujhe hamesha pata hota hai."
2. Search bar (hints switch to comfort dishes: Khichdi, Soup, Curd Rice, Rasam, Idli).
3. **"Kya hua beta?"** symptom chips: 🤒 Fever · 🤧 Cold & cough · 🤢 Pet kharab · 😷 Gala kharab. Tapping one re-sorts the page and mom types a line for it:
   - Fever → "Thermometer kahan rakha hai? Dhoondo."
   - Cold → "Dahi bilkul nahi. Sardi hai tumhe."
   - Pet kharab → "Bahar ka khaya tha na? Sach batao."
   - Gala kharab → "Garam paani mein namak. Gargle. Abhi."
4. A saree-border zigzag strip.
5. **Safety card** (when Fever is selected): "3+ din se bukhaar? Khana baad mein, pehle doctor." with a **Campus hospital** button (simulated contact).
6. **Prescription card** (ruled-paper look): "Doctor ka parcha hai? Photo khicho. Swiggy dawai bhi le aayega, khane ke saath." Button **📷 Upload prescription**. Small print: "A pharmacist approves every Rx medicine · photo deleted after reading".
7. **"Mummy ka menu"** circles with real dish photos: Khichdi, Soup, Curd Rice, Idli, Dal Rice, Rasam, Ginger Tea.
8. **Comfort-food rails, one per selected symptom**, each mixing dishes from several restaurants. Titles: "Bukhaar hai? Garam aur halka" (fever), "Sardi-khaansi? Kuch garam lo" (cold), "Pet ke liye halka khana" (stomach), "Gale ke liye garam aur soft" (throat). Subtitle e.g. **"8 restaurants near you · Mild Prep on request"**. Each dish card: real photo, a tag (**"Maa approved"** for the best matches, otherwise the symptom tag "Halka & garam" / "Garam garam" / "Pet-friendly" / "Soft & warm"), ADD button, dish name, restaurant · delivery time, price.
   - Real live examples at IIT Kharagpur: **Dal Khichdi, PFC, ₹189 (Maa approved)**; **Veg Clear Soup, Banana Leaf Bistro, ₹150 (Maa approved)**; Curd Rice from 8 different restaurants for Pet kharab; Tomato Soup (Smart Pind, ₹105) for cold/throat.
   - How dishes are picked: we run 7 comfort searches through the Swiggy Food MCP (`search_menu`), then our own rule-based comfort scorer reads each dish name and description (good words like khichdi/soup/moong; penalties for fried, spicy, cheese, biryani; symptom-specific avoid words like curd for a cold). Max 2 dishes per restaurant for variety.
   - Adding a dish from Mom Mode auto-adds the cooking note **"Mild Prep please: kam tel, kam masala, no deep fry"** to the food cart.
9. **"Dawai ka dabba"** essentials row with a green tag **"LIVE · KOLKATA STORE"** and the line: "Instamart doesn't reach IITKGP yet. This is real stock from a Kolkata store: what Mom Mode would bring to campus." Real Instamart products with photos and prices, e.g. **Cipla Prolyte ORS Orange Sachet ₹89**, Prolyte ORS Nimbu Paani, electrolyte drinks, a thermometer, tissues, honey, bananas. (Mechanism: Instamart has no store at campus, so the backend shows live stock from our saved Kolkata address and labels it. If the address is switched to one Instamart serves, the tag becomes "LIVE · INSTAMART".)
10. A handwritten **note from mom**, signed "— Mummy 🧡".

Changing the delivery address (tap "IITKGP") reloads both the comfort rails and the essentials for the new location.

### 6.5 Prescription flow ("Get my medicines")
1. Tap **Upload prescription**. Sheet: "Take a photo or choose a file (JPG, PNG or PDF)". Text: "We read the medicine names, match them to real brands and flag anything unclear for you to confirm. A licensed pharmacist approves Rx medicines. We never suggest medicines." Small print discloses that unclear handwriting may be sent to Google Gemini and that the photo is deleted after reading. There's also **"🔍 No parcha handy? Find your medicines"**.
2. **Scanning screen:** the photo with a scanning line and rotating Kalam messages: "Mummy chashma dhoondh rahi hai 👓" → "Doctor ki handwriting… uff" → "Dawaiyan match ho rahi hain" → "Bas ho gaya, beta".
3. **Review sheet "Your prescription"**, tagged e.g. **"READ BY docTR · YOU CONFIRM"** (or "READ BY GEMINI" / "PDF TEXT", whichever OCR tier read it). Each medicine card shows: brand name, **OTC** (green) or **Rx** (red) badge, salt and strength, dose (e.g. "1-0-0 · X3 days"), "Written: 'Aeithral 500'" (what the OCR literally read), price × quantity with a − / + stepper, a remove ×, and **"Dawai ke baare mein ›"** which expands: price · pack · maker, "What it's for", common side-effect chips (from the medicine database).
   - Anything uncertain is highlighted yellow with the reason ("Only a weak match in the drug list", "Similar medicine names, pick the right one", "Some letters unclear") and pick-chips of likely brands plus **"Pharmacist decides"**. The button stays "Confirm N first" until resolved. *Message for the script: a wrong medicine is a safety issue, so the app never silently guesses.*
   - Doctor's advice lines (e.g. "Steam inhalation", "Warm salt water gargles") appear in handwriting below.
   - If two medicines on the list have a known interaction, a red box appears: "⚠️ Pharmacist will check these together".
   - "Estimated MRP total ₹…" and the button **Add to cart**.
4. **"+ Add a medicine yourself"** opens the medicine shop (6.6).
5. **Add to cart** → medicines join the **same "Essentials cart"** as the ORS etc. Toast "Dawaiyan cart mein 🧡". Rx items show an Rx tag; a note says **"📋 Parcha attached. A licensed pharmacist checks your Rx medicines before dispatch. Your prescription is deleted after this order."** Bill details (item total, delivery fee, handling fee) marked ESTIMATE → **Proceed to pay** → pay sheet (UPI / card / cash on delivery, "SIMULATED · no real payment or order") → **"Order placed!"** with tracking steps: Order placed → **Pharmacist verified your parcha** → Packing your items → Out for delivery → Delivered (steps tick over every few seconds), tagged "SIMULATED ORDER".

**How the reading works (one line in the script is enough):** HeyDoc's tiered OCR chain (HeyDoc is our earlier project): PyMuPDF reads PDFs with a text layer → otherwise image clean-up + docTR (runs locally, free) → Google Gemini only when docTR is unsure. Every line is then matched against **~2.46 lakh Indian medicine brands** to get the exact brand, salt and Rx/OTC status.

Real results on our specimen prescriptions (docTR only): specimen 2 read "Aeithral 500" → matched **Azithral 500 Tablet**, plus Montair-LC and Ascoril LS correctly; the smudged "Rolo650" was flagged for the student to confirm instead of being guessed.

### 6.6 Medicine shop ("Dawai dhoondo")
- Header: "Dawai dhoondo · Delivered by Swiggy · SIMULATED catalogue", search box "Search medicine, e.g. Dolo 650". Empty state in mom's handwriting: "Parcha mein jo likha hai, wahi dhoondo. Apne mann se dawai nahi, beta."
- Typing shows a **two-column product grid** (like Instamart): drawn pack illustration (blister strip, syrup bottle, tube, sachet… coloured per brand; the database has no photos), OTC/Rx badge, pack size, price, name, salt, and a maroon **+** that becomes a − 2 + stepper.
- Tap a card → **medicine page**: big pack picture, name, maker, pack, price with **ADD**/stepper, "Rx · needs a prescription" note where relevant, **"Salts in this medicine"** (each salt with strength), "What it's for", "Common side effects", "Don't mix without asking your doctor" (interacting drugs tagged LIFE-THREATENING / SERIOUS…), and the disclaimer.
- A maroon bar "N dawai added · ₹X est." → **Review** returns to the prescription list.
- If the list has Rx medicines but no prescription was uploaded, the button becomes **"Upload parcha for Rx dawai"**. Rx medicines can't be ordered without a prescription.

### 6.7 Normal Instamart tab
Lavender theme. At IITKGP a dashed banner reads: "🏫 Instamart doesn't deliver to IITKGP yet. Showing live stock from a Kolkata store: what a campus store would carry." Category tiles (ORS, Fruits, Bread, Milk, Biscuits, Tissues) and a real product grid.

### 6.8 Restaurant menu and food cart
Tapping a dish's name opens the real restaurant menu (live from `get_restaurant_menu`): header with rating, offers slider, "Free delivery above ₹199", menu search, veg/non-veg/bestseller chips, collapsible sections, ADD buttons, cart bar. Food cart → pay sheet → "Order placed!" (simulated).

---

## 7. Live vs simulated (be precise in the voice-over)

| Part | Status | Swiggy MCP tool |
|---|---|---|
| Saved addresses (IITKGP) | **Live** | Food `get_addresses` |
| Home feed restaurants | **Live** | Food `search_restaurants` |
| "What's on your mind?" + "Mummy ka menu" photos | **Live** | Food `search_menu` |
| Comfort-food rails (dishes, prices, photos, restaurants) | **Live data**, ranked by **our** comfort scorer | Food `search_menu` |
| Restaurant menu page | **Live** | Food `get_restaurant_menu` |
| Dawai ka dabba + Instamart tab products | **Live** Instamart stock (from a Kolkata address, labelled) | Instamart `search_products` |
| "Instamart doesn't reach campus" | **Live fact**: 0 products at IITKGP | Instamart `search_products` |
| Prescription OCR + brand matching | **Real**, our backend (docTR / Gemini + medicine database) | none |
| Medicine search, info, interactions | **Real data** from an Indian medicine database; catalogue labelled simulated | none |
| Carts, payment, order placement, tracking | **Simulated** in our app (we never place real orders on production) | none |
| Pharmacist verification | **Simulated** tracking step | none |
| Campus hospital contact | **Simulated** | none |

About 20 Swiggy MCP calls power one full load of the home page plus Mom Mode. Every call is read-only; the backend blocks any order or payment tool.

---

## 8. Not built yet (don't show or claim)

- The **3-day recovery meal plan** and **meal-linked medicine reminders** ("Remember for me").
- The **campus sickness dashboard**.
- One **combined food + medicine order**: the prototype keeps a food cart and an essentials/medicine cart separately.
- Real Swiggy carts and checkout (by design: production orders would be real).

If the script mentions these, frame them as the roadmap or the business case, not as something on screen. Tell us if you think a short mock screen for the meal plan is worth building before recording.

---

## 9. Happy path to record (suggested order)

1. **Hook (no app yet, or over the splash):** a sick student in a hostel at night. Problem in one breath. Survey stat `[PLACEHOLDER: X% skipped meals when sick]`.
2. **Normal Swiggy home** at IITKGP: biryani, pizza, offers. "Live from Swiggy MCP" chip visible.
3. **Tap MOM MODE** → the flying-mom animation → "Aa gayi main. Ab bolo, kya hua?"
4. Let one nag line play (e.g. "Aur dekho phone. Pet dard toh hoga hi.").
5. **Tap Fever** (and optionally Pet kharab) → mom's line → rails re-sort. Show the **safety card** (3+ days → doctor).
6. Scroll the **comfort rails**: real dishes from many campus restaurants, "Maa approved" tags, "Mild Prep on request". Add **Dal Khichdi (PFC)**.
7. **Dawai ka dabba:** "Instamart doesn't reach IITKGP yet": the campus gap, shown live. Add ORS.
8. **Upload prescription** (specimen 2, warmed up beforehand) → scanning messages → review sheet. Show one confident match (Azithral 500, read from "Aeithral 500"), expand **"Dawai ke baare mein"**, and resolve the flagged line (pick a chip or "Pharmacist decides").
9. **Add a medicine yourself** → medicine shop grid → open a medicine page (salts, what it's for, interactions) → ADD → Review.
10. **Add to cart** → essentials cart with "Parcha attached" note → Proceed to pay → **Order placed** → tracking ticks to "Pharmacist verified your parcha".
11. **Close:** turn Mom Mode off (reverse flight, "Khana time pe khana, haan? 🧡"), then the business line: loyalty, bigger baskets, campus launch kit, and the roadmap (3-day plan, reminders).

Timing guide for ~3 min: hook 15 s · normal home 10 s · Mom Mode reveal 15 s · symptoms + safety 20 s · comfort rails 25 s · essentials gap 15 s · prescription 40 s · medicine shop 20 s · cart + order 20 s · close 20 s.

---

## 10. Open items for the script

- `[PLACEHOLDER]` survey headline stat(s) and number of respondents.
- `[PLACEHOLDER]` team name and college for the title card.
- Whether to record live (real campus data, but rate-limit risk) or in mock mode (safe, but sample data and emoji instead of photos). **Recommended: live, after a warm-up pass.**
- Whether Gemini will be enabled at recording time (changes the review tag from "READ BY docTR" to "READ BY GEMINI" and improves messy handwriting).
- Voice-over language balance (mostly English with the on-screen Hindi lines read out, or more Hinglish).
