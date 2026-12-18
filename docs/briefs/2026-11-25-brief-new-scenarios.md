# Brief: add five new scenarios to the-grill-pm

## Kickoff — for Claude Code

You are Claude Code. Read this whole file, then run it start to finish in one go, in this fresh session.

- Do every step in order. Commit after each step, then go straight on to the next. Do not stop to ask for approval, confirmation or review.
- Every decision is already made in this file.
- If you are resuming after an interruption, run `git log --oneline -10` in the repo, find the last step you committed, and continue from the next one.
- Your final deliverable is a report file named `2026-11-25-report-new-scenarios.md` (see Step 4). Use exactly that name: date, then the word `report`, then the slug.

- This brief file is a private working note. Never copy it into the repo or commit it.

## Background

The Grill (PM Edition) had only one Fintech scenario and two Cybersecurity scenarios, so Fintech sessions always repeated. Five new scenarios were written and are already live in the published artifact. This brief puts the same five files into the GitHub repo so the repo matches the app.

The files below are final. Copy them exactly, byte for byte. Do not edit their wording, numbers or structure. `reviewed_by_human` stays `false`.

## Step 1 — Set up

1. Find the local clone of `tomerseladev/the-grill-pm` under the home folder (a git repo whose `origin` points at that repo). If none exists, clone it to `~/repos/the-grill-pm`.
2. Check out `master` (this repo's only branch; there is no `main`) and pull.
3. Check that none of these five files already exist. If one does, overwrite it with the version below.

## Step 2 — Add the files

Create each file below at the path shown, with exactly the content in its code block. Then commit: `scenarios: add fin-002, fin-003, fin-004, cyber-003, cyber-004`.

### `scenarios/fintech/fin-002.json`

```json
{
  "id": "fin-002",
  "version": 1,
  "domain": "fintech",
  "sub_domain": "lending",
  "difficulty": "medium",
  "time_budget_minutes": 25,
  "title": "Small businesses abandon the loan application",
  "prompt": "Ninefold Lending offers short working-capital loans to small businesses through an online application. Marketing brings plenty of business owners to the form, but most of them never finish it. The ones who do finish often wait days for a decision, and some take a loan from a competitor in the meantime. The head of lending wants more small businesses to get funded through the online channel this year. You are the product manager for the application and decision flow. Design a product or feature to help. Ask me any questions first, then walk me through your approach.",
  "company_context": "Ninefold Lending is a fictional online lender. It offers working-capital loans of up to about 300,000 shekels, repaid over 6 to 18 months. It earns money from interest and a one-time setup fee, and it funds loans from its own balance sheet and a bank credit line.",
  "hidden_facts": [
    {"topic": "users", "question_hint": "who applies", "fact": "Applicants are owners of businesses with 1 to 20 employees: about half are shops and restaurants, a third are service firms such as contractors and clinics, and the rest are online sellers. Most apply from a phone, often in the evening.", "fictional_data": true},
    {"topic": "users", "question_hint": "who drops off most", "fact": "Shop and restaurant owners drop off most. Online sellers finish the form more often because they can connect their sales platform instead of uploading documents.", "fictional_data": true},
    {"topic": "business_goal", "question_hint": "what success means", "fact": "The goal is to grow the number of funded loans from the online channel by 40 percent this year without raising the default rate above its current level of about 4 percent.", "fictional_data": true},
    {"topic": "market", "question_hint": "market and timing", "fact": "Small businesses usually need money within days, for stock, payroll gaps or a broken machine. Banks are slower but cheaper. Owners say speed of decision matters more to them than a slightly lower interest rate.", "fictional_data": true},
    {"topic": "constraints", "question_hint": "legal and risk limits", "fact": "The lender must verify the owner's identity and the business's existence, and must see at least six months of bank statements or sales data before approving. Credit decisions above 150,000 shekels need a human underwriter. Rejected applicants must get a reason.", "fictional_data": true},
    {"topic": "current_product", "question_hint": "how the flow works today", "fact": "The form has 7 steps and asks for 6 months of bank statements as PDF uploads. There is no way to save and return later. After submitting, the applicant gets an email saying a decision will come within 3 business days.", "fictional_data": true},
    {"topic": "data_metrics", "question_hint": "what the funnel shows", "fact": "About 12,000 owners start the form each month. 18 percent submit it. The biggest drop is at the bank-statement upload step, where 45 percent of those who reach it leave. Of submitted applications, 55 percent are approved and 70 percent of approved applicants accept the loan.", "fictional_data": true},
    {"topic": "competition", "question_hint": "what competitors do", "fact": "One competitor promises a decision within an hour for loans under 100,000 shekels by reading bank data directly through open banking. Its prices are higher. Banks offer lower rates but take two to three weeks.", "fictional_data": true},
    {"topic": "timeline_resources", "question_hint": "time and team", "fact": "One designer, four engineers and one credit analyst are available for two quarters. Open-banking access is legally available, but connecting to the main banks takes about two months of integration work.", "fictional_data": true},
    {"topic": "data_metrics", "question_hint": "what happens during the wait", "fact": "Of approved applicants who do not accept, about half say they already took money elsewhere while waiting for the decision.", "fictional_data": true}
  ],
  "traps": [
    {"trap": "Shortening the form by removing checks that the law and the risk team require", "probe": "Which of those steps can you actually remove, given we must verify six months of history before lending?"},
    {"trap": "Treating 'small businesses' as one group instead of choosing between shop owners, service firms and online sellers", "probe": "You said small businesses. Which owners, and why start with them?"},
    {"trap": "Measuring only form completion and ignoring defaults and accepted loans", "probe": "If twice as many people submit, how do you know we are funding good loans and not just more applications?"},
    {"trap": "Focusing only on the form and ignoring the three-day wait after submitting", "probe": "Say everyone finishes the form. What happens to them in the next three days?"}
  ],
  "strong_answer_outline": {
    "clarify_goal": "Restates the goal as more funded online loans, not more submissions, with the default rate held at about 4 percent. Asks about required checks, the decision process and where the funnel leaks, and learns that the upload step and the three-day wait are the two big leaks.",
    "user_segment": "Chooses shop and restaurant owners applying from a phone: they are the largest group and drop off most. Notes online sellers already convert better and leaves them for later.",
    "pain_points": "Ranks three pains: gathering and uploading six months of PDF statements on a phone, no way to save and come back, and a three-day silence after submitting during which they take money elsewhere. Names the upload step as the top pain because 45 percent leave there.",
    "solutions": "Offers distinct options: (1) connect a bank account through open banking instead of uploading statements, (2) save-and-resume with a reminder, (3) an instant pre-decision with a clear range for smaller loans, with final approval after checks. Builds the bank connection first because it fixes the biggest leak and makes faster decisions possible.",
    "tradeoffs": "Accepts two months of integration work before the main win ships and keeps uploads as a fallback for owners who will not connect. Notes that a faster pre-decision could raise defaults and limits it to smaller loans with the human-underwriter rule kept above 150,000 shekels.",
    "metrics": "North star: funded loans per month from the online channel. Supporting: completion of the statement step, time from submit to decision, acceptance rate of approved offers. Guardrail: default rate stays at or below about 4 percent, tracked by monthly cohort.",
    "structure": "Sets out the plan up front: goal, user, pains, solutions, trade-offs, metrics. Moves through it in order and ends with a one-sentence recommendation and what to test first.",
    "pushback": "When pushed on speed versus risk, concedes that faster decisions can attract riskier borrowers, keeps the existing checks, proposes a limited pilot on smaller loans, and says which default numbers would make them pull back."
  },
  "pushback_bank": [
    "Open banking takes two months to build. Why not just shorten the form and ship next month?",
    "A faster decision attracts people who were rejected elsewhere. How do you stop defaults from going up?",
    "Our competitor decides in an hour. Should we promise the same thing?",
    "Many shop owners don't trust giving a lender access to their bank account. What then?",
    "If you add save-and-resume, people might start more forms and never come back. Is that progress?",
    "Why focus on shop owners when online sellers already convert better and are easier to serve?"
  ],
  "reviewed_by_human": false
}
```

### `scenarios/fintech/fin-003.json`

```json
{
  "id": "fin-003",
  "version": 1,
  "domain": "fintech",
  "sub_domain": "consumer-banking",
  "difficulty": "easy",
  "time_budget_minutes": 25,
  "title": "Helping first-salary customers save",
  "prompt": "Pocketfern is a mobile-only bank. Many of its newest customers are young adults who just got their first salary. Most of them spend nearly everything each month, and many dip into overdraft before the next payday. The bank wants these customers to build a savings habit, because customers who save stay with the bank much longer. You are the product manager for the savings experience in the app. Design a product or feature that helps these customers start saving and keep going. Ask me any questions you need first, then take me through your approach.",
  "company_context": "Pocketfern is a fictional mobile-only bank with about 600,000 customers. It earns money from card fees paid by merchants, overdraft interest and the gap between what it pays on savings and what it earns on deposits. The app already has a basic savings account with a fixed interest rate.",
  "hidden_facts": [
    {"topic": "users", "question_hint": "who the customers are", "fact": "About 150,000 customers are aged 21 to 27 and joined in the last two years. Most earn a monthly salary; around a quarter have irregular income from shifts or gig work.", "fictional_data": true},
    {"topic": "users", "question_hint": "what they say", "fact": "In interviews, young customers say they want to save but that whatever is left at the end of the month is close to nothing. Several say they feel bad opening the app near the end of the month.", "fictional_data": true},
    {"topic": "business_goal", "question_hint": "what the bank wants", "fact": "The bank wants to raise the share of young customers who save something every month from 12 percent to 25 percent within a year. Customers who save stay twice as long on average.", "fictional_data": true},
    {"topic": "market", "question_hint": "market situation", "fact": "Young adults switch banks easily, often for a sign-up bonus. Saving apps that round up purchases are popular abroad but are not common locally.", "fictional_data": true},
    {"topic": "constraints", "question_hint": "limits", "fact": "The bank may not move money out of a customer's account without their clear consent for each rule they set up. It cannot give personal investment advice. Any change to interest rates must go through the finance team.", "fictional_data": true},
    {"topic": "current_product", "question_hint": "what exists today", "fact": "Customers can open a savings account and move money into it by hand. There are no goals, no automatic transfers and no reminders. Only 30 percent of young customers have opened a savings account, and most of those are empty.", "fictional_data": true},
    {"topic": "data_metrics", "question_hint": "what the data shows", "fact": "Among young customers, 40 percent go into overdraft at least once a month, usually in the five days before payday. Their balance is highest on the day after payday and falls fast in the first week.", "fictional_data": true},
    {"topic": "competition", "question_hint": "what competitors offer", "fact": "One competitor offers a savings account with a higher interest rate for the first three months. Another lets customers split their salary into pockets automatically on payday.", "fictional_data": true},
    {"topic": "timeline_resources", "question_hint": "time and team", "fact": "A designer, three engineers and a data analyst are available for one quarter. The app releases every two weeks.", "fictional_data": true}
  ],
  "traps": [
    {"trap": "Suggesting a higher interest rate as the main fix when the problem is that nothing is left to save", "probe": "If someone has nothing left at the end of the month, does a better rate change anything for them?"},
    {"trap": "Ignoring the overdraft pattern and pushing money into savings that the customer then needs before payday", "probe": "What happens if we move money to savings and then they go into overdraft four days later?"},
    {"trap": "Measuring only savings accounts opened instead of money saved and kept", "probe": "If accounts opened doubles but they stay empty, did we succeed?"},
    {"trap": "Treating young customers as one group and missing those with irregular income", "probe": "How does your idea work for someone paid by the shift, with no fixed payday?"}
  ],
  "strong_answer_outline": {
    "clarify_goal": "Restates the goal as more young customers saving something every month and keeping it, not just opening accounts. Asks about consent rules, income patterns and the overdraft data, and learns that money is highest right after payday.",
    "user_segment": "Chooses young customers on a monthly salary: most of the group, with a clear payday to build around. Names irregular earners as a second segment that needs a different design later.",
    "pain_points": "Ranks three pains: saving at month end when nothing is left, fear of being short before payday, and no visible goal to save for. Names timing as the top pain because balances peak right after payday.",
    "solutions": "Offers distinct options: (1) save-on-payday, a small automatic transfer the customer sets up once, (2) a safety buffer that pauses or returns savings if the balance runs low before payday, (3) simple goals with progress. Builds save-on-payday with the buffer first because it moves saving to when money exists without causing overdrafts.",
    "tradeoffs": "Keeps transfers small and opt-in to respect consent and to avoid overdrafts, giving up faster balance growth. Notes that the bank earns overdraft interest and accepts that loss for longer customer lifetimes.",
    "metrics": "North star: share of young customers who save something every month. Supporting: average amount kept after 90 days and the share who keep the rule on after three months. Guardrails: overdraft rate in this group does not rise, and rule cancellations and complaints stay low.",
    "structure": "Lays out the plan at the start: goal, user, pains, solutions, trade-offs, metrics. Follows it in order and finishes with a clear recommendation.",
    "pushback": "When challenged on the lost overdraft income or on low amounts, concedes the trade-off, explains why retention matters more, suggests a test with a control group, and says what results would change their mind."
  },
  "pushback_bank": [
    "Overdraft interest is real income for us. Why build something that reduces it?",
    "Saving 50 shekels a month is tiny. Will that really change whether customers stay?",
    "A competitor pays a higher rate for three months. Why not just match it?",
    "People will set up an automatic transfer and cancel it the first time money is tight. How do you prevent that?",
    "Your plan ignores a quarter of the group with irregular income. Is that acceptable?",
    "How would you know saving makes people stay, and not that people who stay happen to save?"
  ],
  "reviewed_by_human": false
}
```

### `scenarios/fintech/fin-004.json`

```json
{
  "id": "fin-004",
  "version": 1,
  "domain": "fintech",
  "sub_domain": "cards-and-disputes",
  "difficulty": "hard",
  "time_budget_minutes": 25,
  "title": "Card disputes that take weeks",
  "prompt": "Cardwyn issues debit and credit cards to retail customers. When a customer sees a charge they don't recognize or a purchase that went wrong, they call the support line to dispute it. Disputes take weeks to resolve, support costs keep rising, and dispute-related complaints are the top reason customers leave. Some disputes also turn out to be customers who simply forgot a purchase. You are the product manager for disputes. Design a product or feature that improves the dispute experience. Ask me your questions first, and then walk me through your approach.",
  "company_context": "Cardwyn is a fictional card issuer with about 1.2 million active cards. It earns money from interchange fees and credit-card interest. Disputes are handled by a back-office team that works with the card networks' dispute rules and deadlines.",
  "hidden_facts": [
    {"topic": "users", "question_hint": "who disputes", "fact": "About 30,000 disputes are opened each month. Around 60 percent are about charges the customer does not recognize, 25 percent are about goods not received or not as described, and 15 percent are duplicate or wrong-amount charges.", "fictional_data": true},
    {"topic": "users", "question_hint": "the other side of the work", "fact": "A back-office team of 45 dispute agents handles the cases. They spend much of their time chasing customers for missing details and receipts.", "fictional_data": true},
    {"topic": "business_goal", "question_hint": "what leadership wants", "fact": "Leadership wants to cut the cost per dispute by a third and lower dispute-related complaints, without raising losses from wrongly refunded charges.", "fictional_data": true},
    {"topic": "market", "question_hint": "market and rules", "fact": "Card network rules give the issuer a fixed window to file each dispute with the merchant's bank, and each filed dispute has a fee. Losing a filed dispute means the issuer absorbs the cost unless it charges the customer back.", "fictional_data": true},
    {"topic": "constraints", "question_hint": "limits", "fact": "Before filing a fraud dispute, the card must be blocked and replaced. The customer must confirm the dispute in writing or in the app. Agents must make the final decision on any refund above 2,000 shekels.", "fictional_data": true},
    {"topic": "current_product", "question_hint": "how it works today", "fact": "Customers can only dispute by phone. Agents type the details into the back-office system. The app shows transactions with a cryptic merchant name, often the legal name of the merchant's company, not the shop name the customer knows.", "fictional_data": true},
    {"topic": "data_metrics", "question_hint": "what the data shows", "fact": "About 30 percent of 'unrecognized charge' disputes are closed after the customer realizes the purchase was theirs, usually once they see the shop's real name. The average dispute takes 24 days to close. Each phone dispute costs about 90 shekels in agent time.", "fictional_data": true},
    {"topic": "competition", "question_hint": "what competitors do", "fact": "Two digital banks show the shop's logo and real name on every transaction and let customers dispute in the app in a few taps. Customers mention this when they leave.", "fictional_data": true},
    {"topic": "timeline_resources", "question_hint": "time and team", "fact": "A team of 1 designer, 6 engineers and 1 operations analyst is available for two quarters. Back-office system changes need the operations team's sign-off.", "fictional_data": true},
    {"topic": "data_metrics", "question_hint": "where cases stall", "fact": "Half of the 24 days is spent waiting for customers to send receipts or answer questions by email.", "fictional_data": true}
  ],
  "traps": [
    {"trap": "Building an in-app dispute button that makes disputing easier but ignores the 30 percent of disputes that are forgotten purchases", "probe": "If disputing gets easier, what happens to the number of disputes that turn out to be the customer's own purchase?"},
    {"trap": "Ignoring the agents and the network deadlines, and only designing the customer screen", "probe": "Once the customer taps 'dispute', what does the agent need to file it before the deadline?"},
    {"trap": "Measuring only customer satisfaction while ignoring losses from wrongly refunded charges", "probe": "How would you know we are not just refunding more money that we then lose?"},
    {"trap": "Treating every dispute type the same", "probe": "Is an unrecognized charge the same problem as a parcel that never arrived?"}
  ],
  "strong_answer_outline": {
    "clarify_goal": "Restates the goal as lower cost per dispute and fewer complaints, without higher losses. Asks about dispute types, network rules and where time is spent, and learns that 30 percent of unrecognized-charge disputes are forgotten purchases and that half the time is spent waiting on customers.",
    "user_segment": "Chooses customers with an unrecognized charge: the largest dispute type and the one with the clearest waste. Names agents as the secondary user whose work must fit the design.",
    "pain_points": "Ranks three pains: not recognizing the merchant name, having to call support to dispute, and slow back-and-forth for receipts. Names the unclear merchant name as the top pain because it creates disputes that should never exist.",
    "solutions": "Offers distinct options: (1) clear merchant names, logos and purchase details on each transaction, shown again when the customer starts a dispute, (2) an in-app dispute flow that collects the right details and receipts by dispute type up front, (3) case status updates in the app. Builds clearer merchant information first because it prevents disputes and lowers cost before any new flow ships.",
    "tradeoffs": "Accepts that an easier in-app flow may raise dispute volume, and puts the merchant-recognition step first to offset it. Keeps agent review for refunds above 2,000 shekels and for unusual patterns, giving up some speed for loss control.",
    "metrics": "North star: cost per resolved dispute. Supporting: share of disputes withdrawn at the merchant-recognition step, days to close, share of cases with complete details at filing. Guardrails: losses from refunded disputes as a share of volume, and missed network deadlines stay at zero.",
    "structure": "States the plan up front, separates dispute types early, follows goal, user, pains, solutions, trade-offs and metrics in order, and ends with a recommendation and a first test.",
    "pushback": "When challenged that easier disputes will increase volume or fraud, concedes the risk, shows how the recognition step and agent review limit it, proposes a pilot with a control group, and names the loss number that would stop the rollout."
  },
  "pushback_bank": [
    "If you make disputing a few taps, won't people dispute everything, including purchases they just regret?",
    "Merchant names come from the card networks. Why do you think we can fix them ourselves?",
    "The operations team says changing the back-office system will take a year. What do you do now?",
    "Some customers dispute charges to get money back dishonestly. How does your plan handle that?",
    "Our biggest cost is agents chasing receipts. Why not start there instead of the customer screen?",
    "How would you prove the drop in disputes came from your change and not from fewer purchases that month?"
  ],
  "reviewed_by_human": false
}
```

### `scenarios/cybersecurity/cyber-003.json`

```json
{
  "id": "cyber-003",
  "version": 1,
  "domain": "cybersecurity",
  "sub_domain": "identity-and-access",
  "difficulty": "medium",
  "time_budget_minutes": 25,
  "title": "Customers who never switch on MFA",
  "prompt": "Gatewren sells a sign-in and identity service to mid-size companies. Its customers' IT admins can turn on multi-factor authentication for their employees, but most companies never finish rolling it out. Several customers had accounts taken over through stolen passwords, and one of them blamed Gatewren publicly. Leadership wants far more of our customers' employees protected by MFA. You are the product manager for the admin console. Design a product or feature that gets more companies to roll out MFA fully. Ask me questions first, then walk me through your approach.",
  "company_context": "Gatewren is a fictional identity provider. Companies pay per employee per month for single sign-on to their work apps. MFA is included in every plan at no extra cost. The admin console is where each customer's IT team manages users, apps and security settings.",
  "hidden_facts": [
    {"topic": "users", "question_hint": "who sets it up", "fact": "Most customers have 200 to 2,000 employees and one to three IT admins, who also handle laptops, printers and help-desk tickets. Few of them are security specialists.", "fictional_data": true},
    {"topic": "users", "question_hint": "why admins stop", "fact": "Admins say rollouts stall because employees flood the help desk with lock-outs and lost-phone tickets in the first week, and managers ask them to switch MFA off for their teams.", "fictional_data": true},
    {"topic": "business_goal", "question_hint": "what leadership wants", "fact": "The goal is to raise the share of employee accounts protected by MFA across all customers from 34 percent to 70 percent within a year, and to reduce account-takeover incidents.", "fictional_data": true},
    {"topic": "market", "question_hint": "market situation", "fact": "Cyber insurers increasingly require MFA for all employees before they renew a policy. Customers ask Gatewren for proof of MFA coverage at renewal time.", "fictional_data": true},
    {"topic": "constraints", "question_hint": "limits", "fact": "Gatewren cannot force MFA on a customer; the customer's admin decides. Some employees, such as warehouse or shop staff, share devices or have no work phone.", "fictional_data": true},
    {"topic": "current_product", "question_hint": "how it works today", "fact": "MFA is a single on-off switch per company, buried in the security settings. Turning it on applies to everyone at once. There is no way to roll it out by group, no report of who has enrolled, and the only methods are a phone app or text message.", "fictional_data": true},
    {"topic": "data_metrics", "question_hint": "what the data shows", "fact": "About 60 percent of customers have tried turning MFA on at least once. 40 percent of those switched it off again within two weeks. Help-desk tickets at customers rise about fivefold in the week MFA is turned on.", "fictional_data": true},
    {"topic": "competition", "question_hint": "what competitors do", "fact": "A larger competitor offers staged rollouts by group, security keys and a coverage report that admins can send to their insurer.", "fictional_data": true},
    {"topic": "timeline_resources", "question_hint": "time and team", "fact": "One designer and five engineers are available for two quarters. The next big wave of customer insurance renewals is in about five months.", "fictional_data": true}
  ],
  "traps": [
    {"trap": "Proposing to force MFA on every customer, ignoring that the customer's admin decides", "probe": "We can't switch it on for them. So what makes an admin choose to turn it on and leave it on?"},
    {"trap": "Designing for employees and forgetting that the admin is the one who rolls it out and absorbs the tickets", "probe": "Who gets the angry calls the morning after MFA goes live?"},
    {"trap": "Ignoring employees without a work phone", "probe": "How does a shop worker with no work phone sign in under your plan?"},
    {"trap": "Measuring only how many companies switch MFA on, not how many stay on and how many accounts are covered", "probe": "If a company switches it on and turns it off a week later, did we win?"}
  ],
  "strong_answer_outline": {
    "clarify_goal": "Restates the goal as more employee accounts covered by MFA and kept on, leading to fewer takeovers. Asks who decides, why rollouts stall and what drives customers, and learns that rollbacks follow help-desk floods and that insurers now demand coverage.",
    "user_segment": "Chooses the small IT team at a mid-size customer who has tried MFA and rolled it back: the biggest gap and the clearest reason. Names employees as secondary users and leaves security-specialist customers for later.",
    "pain_points": "Ranks three pains: an all-at-once switch that floods the help desk, no view of who has enrolled, and employees without phones having no method. Names the all-at-once rollout as the top pain because it causes the rollbacks.",
    "solutions": "Offers distinct options: (1) staged rollout by group with a grace period and enrolment reminders, (2) a coverage report the admin can send to their insurer, (3) more methods, such as security keys or a shared-device option. Builds staged rollout with the coverage report first because it removes the help-desk flood and gives the admin a reason to finish.",
    "tradeoffs": "Accepts slower coverage at first, because groups enrol one by one, in exchange for fewer rollbacks. Leaves new methods for the second release and notes the risk that grace periods leave accounts exposed for longer.",
    "metrics": "North star: share of employee accounts covered by MFA across customers. Supporting: share of rollouts completed within 30 days, rollback rate, report downloads at renewal. Guardrails: help-desk tickets per enrolled employee, and account-takeover incidents.",
    "structure": "Sets out the plan at the start, separates the admin and the employee early, follows goal, user, pains, solutions, trade-offs and metrics, and ends with a recommendation tied to the renewal date.",
    "pushback": "When challenged to just force MFA or to copy the competitor, explains why admin choice matters, accepts what is fair in the comparison, proposes a pilot with customers who rolled back, and says what result would change the plan."
  },
  "pushback_bank": [
    "Why not just make MFA on by default for new customers and be done with it?",
    "Staged rollouts mean some accounts stay unprotected for weeks. Isn't that worse?",
    "The competitor already has all of this. Why would a customer stay with us while we catch up?",
    "Text-message codes can be stolen. Should we even allow them?",
    "Admins are busy. What makes you think they'll open a coverage report at all?",
    "Insurance renewals are in five months. What would you ship before then, and what would you drop?"
  ],
  "reviewed_by_human": false
}
```

### `scenarios/cybersecurity/cyber-004.json`

```json
{
  "id": "cyber-004",
  "version": 1,
  "domain": "cybersecurity",
  "sub_domain": "vulnerability-management",
  "difficulty": "hard",
  "time_budget_minutes": 25,
  "title": "A patching backlog nobody can finish",
  "prompt": "Mendrake Security sells a scanner that finds vulnerabilities on its customers' servers and laptops. Customers say the scanner works too well: each scan lists thousands of findings, the IT team cannot fix them all, and the list only grows. Two customers were breached through a flaw the scanner had already reported months earlier. Leadership wants customers to fix the vulnerabilities that matter, not just see them. You are the product manager for the findings dashboard. Design a product or feature to help. Ask your questions first, then walk me through your approach.",
  "company_context": "Mendrake Security is a fictional vendor. It sells a vulnerability scanner priced per scanned device per year, mostly to companies with 300 to 5,000 devices. Customers see results in a web dashboard and can export them.",
  "hidden_facts": [
    {"topic": "users", "question_hint": "who uses the dashboard", "fact": "In most customers, one security person reviews the findings and sends fix requests to IT teams who own the servers and laptops. The IT teams do the actual patching and rarely log in to the dashboard.", "fictional_data": true},
    {"topic": "users", "question_hint": "what they complain about", "fact": "Security leads say they spend days each month sorting findings in spreadsheets to decide what to send to IT. IT teams complain that requests arrive as long exports with no clear order.", "fictional_data": true},
    {"topic": "business_goal", "question_hint": "what leadership wants", "fact": "Leadership wants to cut the average time customers take to fix critical, exploitable vulnerabilities from about 90 days to under 30, because renewals depend on customers seeing real risk reduction.", "fictional_data": true},
    {"topic": "market", "question_hint": "market situation", "fact": "Buyers are moving from 'how much can you find' to 'how much risk did we remove'. Renewal conversations now include questions about time to fix.", "fictional_data": true},
    {"topic": "constraints", "question_hint": "limits", "fact": "Mendrake cannot install patches itself; customers' IT teams must do it within their own change windows. Some servers cannot be patched quickly because they run old business software.", "fictional_data": true},
    {"topic": "current_product", "question_hint": "how it works today", "fact": "The dashboard lists findings sorted by a severity score from 1 to 10. There is no information on whether a flaw is being exploited in the wild, how important the device is, or who owns it. Findings can be exported as a spreadsheet.", "fictional_data": true},
    {"topic": "data_metrics", "question_hint": "what the data shows", "fact": "A typical customer has about 14,000 open findings. About 4,000 are rated 9 or 10 for severity, but only around 3 percent of all findings are flaws known to be actively exploited. Customers fix about 600 findings a month while about 900 new ones appear.", "fictional_data": true},
    {"topic": "competition", "question_hint": "what competitors do", "fact": "Newer competitors rank findings by whether attackers are exploiting them and by how exposed the device is, and connect to IT ticketing tools so each fix becomes a ticket for the right team.", "fictional_data": true},
    {"topic": "timeline_resources", "question_hint": "time and team", "fact": "A designer, six engineers and a security researcher are available for two quarters. Public data on actively exploited flaws is available for free; data on device importance must come from the customer.", "fictional_data": true},
    {"topic": "data_metrics", "question_hint": "about the breaches", "fact": "Both breaches came through internet-facing servers with a flaw rated 7, which was being actively exploited. The flaws sat in the middle of the list below thousands of higher-rated findings.", "fictional_data": true}
  ],
  "traps": [
    {"trap": "Keeping the severity score as the main sort, even though the breaches came through lower-rated, exploited flaws", "probe": "Both breaches were rated 7. Would your design have put them at the top?"},
    {"trap": "Designing only for the security lead and ignoring the IT teams who actually patch", "probe": "Who actually installs the patch, and what do they see from us today?"},
    {"trap": "Measuring the number of findings closed rather than how fast the dangerous ones are fixed", "probe": "If customers close more findings, but mostly easy, low-risk ones, did we reduce risk?"},
    {"trap": "Promising to fix the backlog without accounting for servers that cannot be patched quickly", "probe": "What do you show for a server that can't be patched for six months?"}
  ],
  "strong_answer_outline": {
    "clarify_goal": "Restates the goal as faster fixing of critical, exploitable flaws, not fewer findings. Asks who sees and acts on findings, what the breaches had in common and what data exists, and learns that only about 3 percent of findings are actively exploited and that the breaches came through rated-7 flaws on internet-facing servers.",
    "user_segment": "Chooses the security lead at a mid-size customer, who decides what to send to IT. Names IT teams as the second user who must receive clear, ordered work, and leaves executives and auditors for later.",
    "pain_points": "Ranks three pains: no way to tell which findings are dangerous, manual sorting in spreadsheets, and fix requests that reach IT as long lists without owners. Names the missing danger ranking as the top pain because it hid both breaches.",
    "solutions": "Offers distinct options: (1) a 'fix first' view ranked by active exploitation and internet exposure, (2) device-importance tags the customer sets once, (3) sending each fix to the right IT team's ticket queue with a due date. Builds the 'fix first' view first because it uses free public data, needs no customer setup and targets the breach pattern.",
    "tradeoffs": "Accepts that the ranking is less complete without customer data on device importance, and adds tagging in the second release. Notes the risk of hiding non-exploited flaws that become exploited later, and keeps the full list one click away with alerts when a flaw's status changes.",
    "metrics": "North star: median days to fix actively exploited flaws on exposed devices, aiming from about 90 toward under 30. Supporting: share of 'fix first' items closed within 30 days, time security leads spend sorting. Guardrails: exploited flaws left open past 30 days, and incidents traced to known findings.",
    "structure": "States the plan up front, makes the 'exploited versus severity' point early, follows goal, user, pains, solutions, trade-offs and metrics, and ends with a recommendation and a pilot plan.",
    "pushback": "When challenged that customers trust the severity score or want everything fixed, explains the breach evidence, concedes what ranking cannot know, offers a side-by-side view during a pilot, and says what result would make them change course."
  },
  "pushback_bank": [
    "Security teams trust the severity score. Why would they accept your ranking instead?",
    "If we tell customers to fix only 3 percent, and a breach comes through the other 97, who gets blamed?",
    "Competitors already connect to ticketing tools. Why isn't that your first release?",
    "Customers won't spend time tagging which devices are important. Then what?",
    "Some servers can't be patched for months. Does your dashboard just show them as failures forever?",
    "How would you prove to a customer at renewal that we reduced their risk?"
  ],
  "reviewed_by_human": false
}
```

## Step 3 — Validate and push

1. Run `python scripts/validate.py` from the repo root. It must print `OK 8 scenarios`.
2. If it prints errors, fix only the formatting of the files (for example, a copy that broke the JSON). Do not change any wording or numbers. Then run it again until it prints `OK 8 scenarios`, and commit the fix: `scenarios: fix copy errors`.
3. If the README lists the scenarios or gives a count, update that list or count to match (4 Fintech, 4 Cybersecurity, with each title). Commit: `docs: list new scenarios`.
4. Push `master`. Run `git ls-remote origin` and confirm the remote `master` hash matches your local `master`.

## Step 4 — Report

Write `2026-11-25-report-new-scenarios.md` at the repo root, commit it (`docs: new scenarios report`) and push. Structure, for pasting back into a chat:

1. **Summary** — two or three lines.
2. **Files added** — path and title of each.
3. **Validator output** — verbatim.
4. **README changes** — what changed, or "none needed".
5. **Problems** — anything that went wrong, verbatim errors included.
6. **Commits** — hashes and messages.
