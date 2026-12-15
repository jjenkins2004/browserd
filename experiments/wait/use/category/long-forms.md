# Long-forms: fill a long multi-step form from given details and stop before the final submit

All flows use test values the agent is given, never submit, and need no sign-in. Observed 2026-12-14 on the Research profile. Where a step would send data to a server I did not click it and say so. Cookie banners were left alone.

## Workflows

### 1. Practice student registration form (DemoQA): fill every field, stop at Submit
- **Steps:** open the form, fill first and last name, email, gender radio, 10-digit mobile, open the date-of-birth picker and choose a date, type a subject in the Subjects autocomplete, tick hobbies, set the picture (upload), type an address, open State and pick one, then City, read the Submit button.
- **Sites:** https://demoqa.com/automation-practice-form ; https://www.tutorialspoint.com/selenium/practice/selenium_automation_practice.php ; https://www.selenium.dev/selenium/web/web-form.html
- **Gets:** a filled form with every required field valid and Submit visible but unclicked.
- **Done when:** the agent has read back each field's value and no required field shows invalid.
- **Needs sign-in:** no.
- **Page behaviour seen:** DemoQA loads instantly as one page; required fields show invalid at once. State is a react-select combobox: click opened a 4-option menu in about 0.2 s, City is disabled until a State is chosen. The date field opens a modal calendar (about 0.3 s) with month and year selects and about 40 day cells. A Google ad iframe and a Criteo ad iframe load beside the form and keep changing. TutorialsPoint uses native selects; picking a State filled the City options synchronously. Selenium's web-form page is static, with a datalist, colour well and slider.
- **Wait cases:** c02, c03, c07, c05, c22, c24, c26, c21.

### 2. Bank registration form (server-rendered): fill the 11 fields, stop before Register
- **Steps:** open the register page, fill first and last name, address, city, state, zip, phone, SSN (a made-up test value), username, password and confirm, then do not click Register.
- **Sites:** https://parabank.parasoft.com/parabank/register.htm
- **Gets:** a form with all 11 fields filled and the Register button unclicked.
- **Done when:** the agent has read back all the values.
- **Needs sign-in:** no (creating an account is the final step, not taken).
- **Page behaviour seen:** old server-rendered page with a jsessionid in every link, no scripts on the fields, no validation until Register is pressed. Text boxes have no accessible names (only the label text beside them).
- **Wait cases:** c02, c01.

### 3. Government eligibility wizard (UK visa checker): answer questions one per page
- **Steps:** open the start page, press Start now, choose a nationality in the select, press Continue, answer "dual British or Irish citizen", continue through the next questions (purpose, length of stay), read the final outcome.
- **Sites:** https://www.gov.uk/check-uk-visa ; other GOV.UK smart answers such as https://www.gov.uk/maternity-paternity-calculator
- **Gets:** the outcome page text (visa needed or not, and why) and the list of answers on the page.
- **Done when:** a result heading replaces the question heading and no question is left.
- **Needs sign-in:** no.
- **Page behaviour seen:** one question per page; each Continue is a full server-rendered navigation (about 0.8 s) to a URL that carries the answers (`/check-uk-visa/y/brazil`). Nationality is a native select of 221 options. A "Your answers" summary grows on each page. A cookie banner sits at the top of every page. No script-heavy waiting.
- **Wait cases:** c13, c07, c02, c16.

### 4. IRS Tax Withholding Estimator: answer the "About You" and later sections, stop before results
- **Steps:** open the IRS page, press Start your estimate, answer the yes/no questions, choose a filing status, answer the spouse questions that appear, press Next, and carry on through income and credits with made-up numbers.
- **Sites:** https://www.irs.gov/individuals/tax-withholding-estimator ; the app is https://apps.irs.gov/app/tax-withholding-estimator
- **Gets:** a filled estimate wizard up to its results page (nothing is sent; the tool asks for no name or SSN).
- **Done when:** the results page with the suggested withholding is showing.
- **Needs sign-in:** no.
- **Page behaviour seen:** the start page is server-rendered, the link goes to a separate single-page app (about 2.3 s, then ready). "Married Filing Jointly" revealed a Spouse section of new questions within about 0.5 s, no reload. The radio inputs are visually hidden tiles, so a uid click timed out after 5 s and a click at the label's pixels worked.
- **Wait cases:** c07, c14, c15, c01 (hidden input click), c02.

### 5. Health plan estimate: ZIP autocomplete, then household questions
- **Steps:** open See plans, click the ZIP box, type a ZIP, wait for the suggestion, pick it, press Continue, then answer household size, ages and income questions.
- **Sites:** https://www.healthcare.gov/see-plans/ ; state marketplaces such as Covered California
- **Gets:** a filled estimate wizard, stopping before any account step.
- **Done when:** the plan list or an estimate summary shows, or the agent is redirected to a state marketplace and reports that.
- **Needs sign-in:** no.
- **Page behaviour seen:** typing without clicking into the box first did nothing (focus was elsewhere). After typing 5 digits the box announced "0 options" and then "1 option" within about 1 s (a debounced fetch). Enter on the option put "Los Angeles County, CA 90012" in the box. Continue then showed an error "pick a location from the list" and named the state marketplace, so a California ZIP does not continue on this site.
- **Wait cases:** c11, c02, c16, c06.

### 6. GEICO auto quote: ZIP, then the first quote pages
- **Steps:** open the auto page, type a ZIP in the start form, follow Get a Quote, on the first page type a date of birth, read the next question, fill the following pages (name, address, vehicle) with test values and stop before the page that asks for a final review or purchase.
- **Sites:** https://www.geico.com/auto-insurance/ ; https://sales.geico.com/?POL_ratedZip5=90012&insurancetype=auto&soa=00001
- **Gets:** a quote flow filled to the page before the price, nothing bought.
- **Done when:** the agent has reached the last details page and the next step would show prices.
- **Needs sign-in:** no.
- **Page behaviour seen:** the ZIP box on the marketing page is a form whose Get a Quote link updates its URL as you type (the ZIP is in the query). The quote site took about 4 s to load, then showed "Let's get started" with a date field that masks as typed (01011990 became 01/01/1990) and a cookie dialog at the foot. I did not press Next, since it posts the answers.
- **Wait cases:** c02, c13, c14, c08, c26.

### 7. Progressive auto quote: ZIP start
- **Steps:** open the auto page, choose the product (Auto) in the combobox, type a ZIP, press Get a quote, then fill the pages that follow.
- **Sites:** https://www.progressive.com/auto/ ; https://www.thezebra.com/auto-insurance/ ; https://insurify.com/car-insurance/
- **Gets:** a filled quote flow up to the price page.
- **Done when:** the agent reaches the last details page.
- **Needs sign-in:** no.
- **Page behaviour seen:** Progressive's page loaded without a bot check; the ZIP box took text in about 0.4 s and a product combobox sits beside it. I did not press Get a quote. Insurify prefilled the ZIP from the visitor's location (a local ZIP) and repeats the ZIP box six times down the page. The Zebra's first ZIP box is hidden (a fill timed out after 5 s); a second box lower down is the visible one. Heavy marketing pages, long, with ratings and carousels.
- **Wait cases:** c02, c13, c14, c22, c27.

### 8. Chat-style insurance quote (Lemonade renters)
- **Steps:** open the renters page, follow CHECK OUR PRICES, answer the chat prompts ("Did you ever get a quote?", then address, move-in, coverage), stop before payment.
- **Sites:** https://www.lemonade.com/renters
- **Gets:** a chat quote answered up to the price.
- **Done when:** the chat shows the price and a pay step.
- **Needs sign-in:** no.
- **Page behaviour seen:** the link redirected twice (onboarding/start to `chat.lemonade.com/initial/flow?p=renters`, about 3 s). The first message and Yes/No buttons render, but a modal cookie dialog sits over them and the accessibility view shows only the dialog, so the agent cannot read the first question without handling the banner. Each answer is a chat bubble, so each unlocks the next question.
- **Wait cases:** c16, c07, c14, c19, c26.

### 9. UK comparison site quote (Compare the Market)
- **Steps:** open the car insurance page, read the quote form's first fields (registration, postcode), fill them, step through the pages.
- **Sites:** https://www.comparethemarket.com/car-insurance/
- **Gets:** a filled quote flow, stopping before results.
- **Done when:** the last details page is filled.
- **Needs sign-in:** no.
- **Page behaviour seen:** only a modal cookie dialog ("We use cookies") appeared in the page view, with Performance, Marketing, Functionality toggles; nothing under it could be read. This is a cookie-wall case: without touching it the agent sees no form.
- **Wait cases:** c19, c01.

### 10. Benefit finder: choose life events, apply, open a result's eligibility questions
- **Steps:** open the benefit finder, tick a category (for example Death), press Apply selections, read the result count, open the first result and its eligibility questionnaire.
- **Sites:** https://www.usa.gov/benefit-finder ; https://www.benefits.gov
- **Gets:** the number of results (6 for Death) and the first question of one eligibility wizard.
- **Done when:** the first question of a benefit's questionnaire is showing, or the agent has listed all results.
- **Needs sign-in:** no.
- **Page behaviour seen:** the checkboxes are visually hidden; a uid click timed out after 5 s and a click on the label worked. Apply selections navigated (about 1 s) to `?t=35&pg=1` with "1-5 of 6 results" and paging. Government page, no ads.
- **Wait cases:** c13, c01, c06, c07.

### 11. Visa application form on a bot-checked portal (DS-160)
- **Steps:** open the start page, choose a consular post, read the question.
- **Sites:** https://ceac.state.gov/genniv/
- **Gets:** a started, unsent application.
- **Done when:** not reachable by an agent as seen.
- **Needs sign-in:** no, but it creates an application id.
- **Page behaviour seen:** a "Performing security verification" interstitial ("Just a moment...") appeared at once and held the page. Not attempted further.
- **Wait cases:** c17, c16.

## Sites to avoid

- https://ceac.state.gov/genniv/ : a security-verification interstitial on load.
- https://www.comparethemarket.com/car-insurance/ and https://www.lemonade.com/onboarding/start : a modal cookie dialog hides the form from the page view until it is dealt with; we leave banners alone, so the agent cannot read the first question.
- https://form.jotform.com/233644137631957 : the form is gone ("Form is missing"); use a form URL known to exist.
- https://ircc.canada.ca/english/visit/visa-tool.asp : returns a 404; the old path moved.
- Quote funnels (Progressive, GEICO Next, Insurify COMPARE, Lemonade chat answers): the first Next or Get a quote posts the answers and creates a quote record. Fine for flows that stop at the ZIP or first page; do not run them past that without a rule on what counts as submitting.
- Zebra, Insurify: very long marketing pages with the same ZIP box repeated and some hidden; pick the visible one.
