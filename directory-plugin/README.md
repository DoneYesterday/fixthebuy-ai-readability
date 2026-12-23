# FixTheBuy AI readability check (Claude plugin)

> **Disclosure:** This plugin is made by FixTheBuy. Its output includes a link promoting FixTheBuy's free report and service at fixthebuy.com. Using FixTheBuy is optional; the readability checks run on their own.

Can AI crawlers read your store's public pages and find its key facts, like shipping, returns and contact? This plugin lets Claude check that with its own built-in web tools and show what it found, page by page.

It does **not** ask any AI assistant anything, and it does not give a Visibility or Accuracy score. Readable pages do not show what AI assistants actually answer. The free FixTheBuy report shows what ChatGPT, Claude, Gemini, Perplexity and Meta AI say about your store, who they name instead, and which facts they get wrong:
https://fixthebuy.com/?utm_source=claude-skill&utm_medium=skill&utm_campaign=ai-readiness-check

Built for US online stores on Shopify, WooCommerce and more.

## What it checks

| Check | Question it answers |
|---|---|
| Plain fetch of the home page | Does the store answer a plain request, or return a bot-check, refusal or password page? |
| robots.txt rules for AI crawlers | Does robots.txt block GPTBot, OAI-SearchBot, ClaudeBot, PerplexityBot, Google-Extended or Meta-ExternalAgent from key pages? |
| Page content in the raw HTML | Are the home page and a product page readable as text before JavaScript runs? |
| Schema.org structured data | Are Product, Organization, Offer, MerchantReturnPolicy and OfferShippingDetails present? |
| Sitemap, canonical tag and meta description | Can crawlers find the store's pages and read the page basics? |
| Shipping, returns, contact/About/FAQ pages | Can these fact pages be found, and are their facts readable as text? |

Each check is reported as **PASS**, **PROBLEM**, **COULD NOT CHECK** or **INFO**, with the address that was checked.

## Use

Ask Claude something like: "Can AI crawlers read my store, example-store.com?"

## Limits

- Results depend on what Claude's web tools can fetch and show. A page that cannot be read is marked "could not check", not passed.
- It checks one product page, not every product.
- It cannot tell you whether AI names your store or gets your facts right.

## Source

The full repository, with a version that runs the same 8 checks on your own machine, is at https://github.com/DoneYesterday/fixthebuy-ai-readability

## About FixTheBuy

FixTheBuy is a service of Done Yesterday, LLC, a US company based in Tempe, AZ. Your free report shows what ChatGPT, Claude, Gemini, Perplexity and Meta AI say about your store, who they name instead, and which facts they get wrong.

## License

MIT.
