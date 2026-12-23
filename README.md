# FixTheBuy AI readability check (Claude skill)

> **Disclosure:** This skill is made by FixTheBuy. Its output includes a link promoting FixTheBuy's free report and service at fixthebuy.com. Using FixTheBuy is optional; the readability checks run on their own.

Can AI crawlers read your store's public pages and find its key facts, like shipping, returns and contact? This skill checks that from your own machine and shows what it found, page by page.

It does **not** ask any AI assistant anything, and it does not give a Visibility or Accuracy score. Readable pages do not show what AI assistants actually answer. The free FixTheBuy report shows what ChatGPT, Claude, Gemini, Perplexity and Meta AI say about your store, who they name instead, and which facts they get wrong:
https://fixthebuy.com/?utm_source=claude-skill&utm_medium=skill&utm_campaign=ai-readiness-check

Built for US online stores on Shopify, WooCommerce and more.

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
