# What each check means

Plain-language notes for explaining the AI readability report. None of these checks shows what ChatGPT, Claude, Gemini, Perplexity or Meta AI actually say about a store.

## Plain fetch of the home page
Can a plain automated request read the home page? Some stores answer with a bot-check or firewall page, a "too many requests" error, or a password page. If a plain request cannot read the page, some crawlers may have the same problem, but this check cannot prove how each AI crawler is treated.

## robots.txt rules for AI crawlers
robots.txt tells crawlers which pages they may fetch. The report checks the rules for:
- GPTBot and OAI-SearchBot (ChatGPT)
- ClaudeBot (Claude)
- PerplexityBot (Perplexity)
- Google-Extended (a robots.txt token Google uses for Gemini)
- Meta-ExternalAgent (Meta AI)

If a crawler has its own group of rules, that group is used. Otherwise the rules for all crawlers (`*`) apply. A missing robots.txt means crawlers are allowed by default.

## Page content in the raw HTML
Some crawlers read the raw HTML and do not run JavaScript. If the home page or a product page has very little readable text in the raw HTML, key facts may be added only by JavaScript and may be harder for those crawlers to read.

## Schema.org structured data
Structured data (JSON-LD or microdata) labels facts such as the product, price, offer, brand and return policy in a machine-readable way. The report lists which of Product, Organization, Offer, MerchantReturnPolicy and OfferShippingDetails were found on the home page and one product page.

## Sitemap, canonical tag and meta description
A sitemap lists the store's pages. A canonical tag tells crawlers which address is the main version of a page. A meta description summarizes the page. A noindex tag asks search engines not to index the page.

## Shipping, returns, and contact pages
Shoppers ask AI about shipping times and costs, returns, and how to reach a store. The report checks whether those pages can be found from the home page, the product page or the sitemap (or at common addresses), and whether their facts are readable as text. A policy hosted on another site that loads its text with JavaScript is reported as a problem, because the raw HTML has almost no text.

## Result labels
- **PASS**: the check found what it looked for.
- **PROBLEM**: the check found something that may make the store's pages or facts harder to read.
- **COULD NOT CHECK**: the page could not be fetched or read, so no conclusion is drawn.
- **INFO**: worth knowing, but not clearly a problem.

## What this check cannot tell you
Readable pages do not show what AI assistants actually answer. The free FixTheBuy report shows what ChatGPT, Claude, Gemini, Perplexity and Meta AI say about a store, who they name instead, and which facts they get wrong:
https://fixthebuy.com/?utm_source=claude-skill&utm_medium=skill&utm_campaign=ai-readiness-check
