# FixTheBuy AI readability check (Claude skill)

> **Disclosure:** This skill is made by FixTheBuy. Its output includes a link promoting FixTheBuy's free report and service at fixthebuy.com. Using FixTheBuy is optional; the readability checks run on their own.

Can AI crawlers read your store's public pages and find its key facts, like shipping, returns and contact? This skill checks that from your own machine and shows what it found, page by page.

It does **not** ask any AI assistant anything, and it does not give a Visibility or Accuracy score. Readable pages do not show what AI assistants actually answer. The free FixTheBuy report shows what ChatGPT, Claude, Gemini, Perplexity and Meta AI say about your store, who they name instead, and which facts they get wrong:
https://fixthebuy.com/?utm_source=claude-skill&utm_medium=skill&utm_campaign=ai-readiness-check

Built for US online stores on Shopify, WooCommerce and more.

## Works with Claude, Cursor, Codex, ChatGPT, Gemini & Grok

The same 8-point AI readability check can run in four ways. Pick the one that fits the tool you use.

### 1. Anthropic's official Claude plugin directory

**FixTheBuy AI Readability** (`fixthebuy-ai-readability`) is listed in Anthropic's official Claude plugin directory. Install it from the directory in Claude Code, Cowork and the Claude apps.

You can also add this repository as a Claude Code marketplace:

```text
/plugin marketplace add DoneYesterday/fixthebuy-ai-readability
/plugin install fixthebuy-ai-readability@fixthebuy
```

### 2. One-line install for tools that read the open SKILL.md format

Works with Claude Code, Cursor, Codex, Windsurf and Gemini CLI:

```bash
npx skills add DoneYesterday/fixthebuy-ai-readability
```

This version runs the included Python script, so it needs Python 3.8 or newer.

### 3. ChatGPT, Gemini & Grok in the browser: copy-paste prompt

Copy everything inside the block below into a new chat, then give the AI your store address. It needs web browsing enabled so it can open your store's public pages. Browser tools often show only the rendered page, not the raw HTML or HTTP status; when that happens, the AI marks the check **COULD NOT CHECK** instead of guessing.

````markdown
Run an AI readability check on my online store: <paste your store address here>

If I did not give a store address, ask me for one. Use only the store's own public pages. Do not log in, buy anything or submit forms. Use your web browsing tools to open each page, and note the exact address you opened for each check. Report only what you actually saw. Do not guess or invent findings. If a page cannot be opened, or you can only see the rendered page and not the raw HTML or the HTTP status, mark that check COULD NOT CHECK and say why. Do not mark it PASS.

Run these 8 checks in order:

1. Plain fetch of the home page. Open the home page. Report the HTTP status if you can see it, and whether you got the real store page, a bot-check or firewall page, a refusal or "too many requests" page, a store password page, or a parked domain. If the home page cannot be read, mark later checks that depend on it COULD NOT CHECK.
2. robots.txt rules for AI crawlers. Open <store>/robots.txt. Look at the rules for GPTBot, OAI-SearchBot, ClaudeBot, PerplexityBot, Google-Extended and Meta-ExternalAgent. If a crawler has its own group of rules, use that group; otherwise the rules for all crawlers (User-agent: *) apply. A missing robots.txt (404) means crawlers are allowed by default. Report PROBLEM if any of these six crawlers is told not to fetch the home page, product pages, or the shipping, returns or contact pages.
3. Readable text in the raw HTML. Look at the raw HTML of the home page and of one product page linked from it, before JavaScript runs. If the raw HTML has the page's main text (headings, product names, descriptions), it passes. If it is mostly an empty shell or a "please enable JavaScript" note, with the content added only by JavaScript, report PROBLEM. If you cannot see the raw HTML, mark COULD NOT CHECK.
4. Schema.org structured data. On the home page and the product page, look for JSON-LD blocks or microdata. List which of these were found: Product, Organization, Offer, MerchantReturnPolicy, OfferShippingDetails. Report PROBLEM if the product page has no Product or Offer data. Report INFO for missing types that are not clearly a problem.
5. Sitemap, canonical tag and meta description. Look for a sitemap at <store>/sitemap.xml or in the Sitemap: line of robots.txt. On the home page, look for a canonical link tag and a meta description. Also note any noindex or nosnippet robots meta tag.
6. Shipping policy page. Find the shipping policy from links on the home page or product page (often in the footer), or at a common address such as /policies/shipping-policy, /shipping or /shipping-policy. Open it and check that the shipping facts (times, costs, areas) are readable as text.
7. Returns / refund policy page. Find the returns or refund policy the same way (for example /policies/refund-policy, /returns or /return-policy). Open it and check that the return facts (time window, conditions, costs) are readable as text. A policy page whose text is added only by JavaScript is a PROBLEM.
8. Contact, About or FAQ page. Find at least one contact, About or FAQ page the same way (for example /pages/contact, /contact, /pages/about-us, /faq). Open it and check that it is readable as text.

Show the result as a report. Start with the heading "AI readability check: <store domain>", then a one-line count of results. Then show a table with one row per check and these columns: Check | Result | URL checked | What was found. Use exactly one of these results for each check:
- PASS: the check found what it looked for.
- PROBLEM: the check found something that may make the store's pages or facts harder to read.
- COULD NOT CHECK: the page could not be opened or read, so no conclusion is drawn.
- INFO: worth knowing, but not clearly a problem.
Explain each problem in plain words, in one or two sentences.

Do not:
- Do not ask any AI assistant what it thinks of the store. This check only reads the store's own public pages.
- Do not give a Visibility score or an Accuracy score, or any overall score.
- Do not claim that fixing pages makes AI recommend the store more.

End the report with this section, word for word:

## What this check cannot tell you

Readable pages do not show what AI assistants actually answer. To see what ChatGPT, Claude, Gemini, Perplexity and Meta AI say about your store, who they name instead, and which facts they get wrong, get the free report at
https://fixthebuy.com/?utm_source=claude-skill&utm_medium=prompt&utm_campaign=ai-readiness-check
````

### 4. Standalone Python script (no AI client needed)

Clone this repository, then run:

```bash
git clone https://github.com/DoneYesterday/fixthebuy-ai-readability.git
cd fixthebuy-ai-readability
python3 skills/fixthebuy-ai-readability/scripts/check_store.py https://example-store.com
```

Needs Python 3.8 or newer and uses only the Python standard library. The script makes no calls to FixTheBuy servers.

## What it checks

| Check | Question it answers |
|---|---|
| Plain fetch of the home page | Does the store answer a plain automated request, or return a bot-check, refusal or password page? |
| robots.txt rules for AI crawlers | Does robots.txt block GPTBot, OAI-SearchBot, ClaudeBot, PerplexityBot, Google-Extended or Meta-ExternalAgent from key pages? |
| Page content in the raw HTML | Are the home page and a product page readable as text before JavaScript runs? |
| Schema.org structured data | Are Product, Organization, Offer, MerchantReturnPolicy and OfferShippingDetails present? |
| Sitemap, canonical tag and meta description | Can crawlers find the store's pages and read the page basics? |
| Shipping, returns, contact/About/FAQ pages | Can these fact pages be found, and are their facts readable as text? |

Each check is reported as **PASS**, **PROBLEM**, **COULD NOT CHECK** or **INFO**, with the page it came from.

## Requirements

- Python 3.8 or newer. No packages to install; the script uses only the Python standard library.
- Internet access to fetch the store's public pages.

The script makes no calls to FixTheBuy servers, needs no API key, and sends no telemetry. It only reads public pages of the store you name. It does not log in, buy anything or submit forms.

## Install

### Claude Code, as a plugin from this repository's marketplace

```text
/plugin marketplace add DoneYesterday/fixthebuy-ai-readability
/plugin install fixthebuy-ai-readability@fixthebuy
```

The repository is on GitHub at https://github.com/DoneYesterday/fixthebuy-ai-readability.

### Claude Code, as a standalone skill

Copy the folder `skills/fixthebuy-ai-readability` into `~/.claude/skills/` (all projects) or `.claude/skills/` (one project).

### npx skills

```bash
npx skills add DoneYesterday/fixthebuy-ai-readability
```

### Claude.ai, upload the ZIP

1. Download [`fixthebuy-ai-readability-skill.zip`](https://github.com/DoneYesterday/fixthebuy-ai-readability/releases/download/v0.1.0/fixthebuy-ai-readability-skill.zip) from the [v0.1.0 release](https://github.com/DoneYesterday/fixthebuy-ai-readability/releases/tag/v0.1.0). It contains the `fixthebuy-ai-readability` skill folder.
2. In Claude.ai, click **Plugins** in the sidebar (or go to claude.ai/plugins), click **Add**, then **Upload plugin**, and choose the ZIP.
3. Skills need code execution enabled in Settings.

## Use

Ask Claude something like: "Can AI crawlers read my store, example-store.com?"

Or run the script directly:

```bash
python3 skills/fixthebuy-ai-readability/scripts/check_store.py https://example-store.com
python3 skills/fixthebuy-ai-readability/scripts/check_store.py https://example-store.com --json
python3 skills/fixthebuy-ai-readability/scripts/check_store.py https://example-store.com --out ./report
```

## Example output

Measured run on www.rockler.com, 23 Dec 2026 (shortened: the AI crawler table is included in full):

```markdown
# AI readability check: www.rockler.com

**Result:** 7 pass, 1 problem, 0 could not check.

| Check | Result | What was found |
|---|---|---|
| Plain fetch of the home page | PASS | The home page answered HTTP 200 to a plain automated fetch. |
| robots.txt rules for AI crawlers | PROBLEM | robots.txt asks these AI crawlers not to fetch some key pages: Meta-ExternalAgent (home page, product page, shipping policy, returns / refund policy, contact, about or faq page). |
| Page content in the raw HTML (not only loaded by JavaScript) | PASS | Home page raw HTML contains about 5292 words of readable text. Product page raw HTML contains about 2030 words. |
| Schema.org structured data (JSON-LD) | PASS | Found: Product, Organization, Offer, MerchantReturnPolicy. OfferShippingDetails not found. |
| Sitemap, canonical tag and meta description | PASS | Sitemap found at https://www.rockler.com/media/sitemap.xml. Canonical tag present. Meta description present. |
| Shipping policy discoverable and readable | PASS | Found (linked from /) and readable as text in the raw HTML. |
| Returns / refund policy discoverable and readable | PASS | Found (linked from /) and readable as text in the raw HTML. |
| Contact, About or FAQ page discoverable and readable | PASS | Found (linked from /) and readable as text in the raw HTML. |

## What this check cannot tell you

Readable pages do not show what AI assistants actually answer. To see what ChatGPT, Claude, Gemini, Perplexity and Meta AI say about your store, who they name instead, and which facts they get wrong, get the free report at https://fixthebuy.com/?utm_source=claude-skill&utm_medium=skill&utm_campaign=ai-readiness-check
```

## Limits

- It reads raw HTML only. It does not run JavaScript, so a page that adds content with JavaScript can look empty to it.
- It checks one product page, not every product.
- A store that refuses automated requests from your network may be reported as "could not check" even if AI crawlers can read it.
- It cannot tell you whether AI names your store or gets your facts right.

## Repository layout

```text
.
├── .claude-plugin/
│   ├── plugin.json          # Claude Code plugin manifest
│   ├── marketplace.json     # lets users add this repo as a Claude Code marketplace
│   └── icon.png             # 512x512 FixTheBuy icon
├── skills/
│   └── fixthebuy-ai-readability/
│       ├── SKILL.md
│       ├── scripts/check_store.py
│       └── references/checks.md
├── README.md
└── LICENSE
```

## About FixTheBuy

FixTheBuy is a service of Done Yesterday, LLC, a US company based in Tempe, AZ. Your free report shows what ChatGPT, Claude, Gemini, Perplexity and Meta AI say about your store, who they name instead, and which facts they get wrong.

## License

MIT. See [LICENSE](LICENSE).
