# The MEP Button (Preview Panel)

The MEP button is MEP's on-page debug/preview tool. The current MEP Next panel
is the only in-page panel; source is `assets/source/mep-overlay.js`, with URL assembly in
`mep-overlay-logic.js` and country/IP spoofing in `spoof-country-ip.js`.
The legacy preview panel was removed upstream; `?mepnext=off` no longer
selects it. Drawer styling is in `mep-overlay.css`; highlighting uses
`mep-overlay-highlight.js` and `mep-overlay-highlight.css`.

## When it appears

Preview mode is `config.mep.preview`, true when **`mepButton !== 'off'`** AND any
of:
- the environment is **not prod** (localhost/preview/stage), or
- the URL has a **`?mep`** param (even empty `?mep`), or
- `mepButton` is explicitly set.

These conditions enable preview mode; the current floating button and drawer
also require authentication through Milo's Sidekick-auth integration. Both
remain hidden until authentication succeeds, and hide again on auth loss.
Appending **`?mep`** enables preview mode on **any** environment (incl. prod),
but does not bypass authentication.
Hide it with **`mepButton=off`** (preview overrides still apply).

## Anatomy

The current MEP Next UI is a floating button (`.mep-fab`) that opens the
`#mep-drawer`, with **Actions** and **Summary** tabs. Actions include highlight
toggles, preview-link/manifest-parameter/manifest-manager controls, country
spoofing, and loading a manifest. Its Summary shows page consent, Lingo, M@S,
and CaaS information. The UI requires authentication.

**Per-manifest cards** (`getManifestList()` in `mep-overlay-logic.js`), show:
- Ordinal + filename, linked to the manifest to **open/edit** it.
- Target activity name (if any).
- **Selected experience** — the variant chosen on load, shown as the pre-selected
  dropdown option, or "default (control)" if none matched.
- `source` (pzn / pzn-roc / promo / target / mep param), `Consent req`
  (`consentType`), and `Allowed User Countries` (`countryRestriction`) when set.
- For promos: Active/Inactive/Complete status and a schedule timeline when
  both bounds are present, with an **`?instant=<iso>`** link at the start date.
- `Last Seen` (from the MMM data API) when available.
- An **experience `<select>` dropdown**: `None (Don't add manifest)` /
  `Default (control)` / each variant name.

**MEP vs Target priority:** a Target activity appearing first is not proof of
an inherent Target-over-MEP rule. Milo compares `manifest-execution-order`
first (`First` → `Normal` → `Last`), then `manifest-type`
(`Personalization` → `Promo` → `Test`) for both sources. Change those values
in the manifest's `helix-info` sheet, not by rearranging the drawer. See
`enable-and-qa.md` → *Priority: MEP vs Target*; use Highlight Changes to verify
the actual conflicting element.

## Region / locale preview

Region/market spoofing is **delivery-side, not a DA feature** — so it's not a DA
product request. The MEP Next region/market control writes
**`?akamaiLocale=<cc>`** for Milo's geo resolution and, for supported countries,
**`mboxOverride.browserIp=<ip>`** so Adobe Target's IP-based geo-fencing uses
the same country. This drives `countryip(...)` audiences and market-priced
commerce; you can change the control and preview the effect. Delivery code can
tell it's running inside **DA's live preview** by checking for the
**`?dapreview=on`** query parameter. Note: making DA itself switch the editor to
a different locale was discouraged — it breaks the live-preview model (the
editor is still editing the underlying page, not the spoofed locale). To simply
jump to a page's counterpart in another locale, the existing **`Locales` plugin**
already does that.

## How the Preview URL is built (current MEP Next)

The current `mep-overlay-logic.js` rebuilds the href on the drawer's **Preview**
button (`.mep-footer a.con-button`) when controls change:

1. Collects every selected `<option>` and text input. For each manifest it
   serializes `"<manifestPath>--<variant>"`; a newly typed manifest path is added
   as just its path.
2. Joins them with `---` and sets **`?mep=<manifestPath>--<variant>---<path2>--<variant2>…`**
   on a copy of the page URL.
3. Folds the toggles into query params (and mirrors highlight flags onto
   `document.body` datasets through `toggleHighlight()` so the current page
   updates live). The **Manifest Parameters** toggle removes the forced
   manifest list but keeps a bare `?mep`
   in the preview URL, so the MEP button remains available without applying
   manifest parameters. Its choice persists in `sessionStorage` until the tab
   closes.

| Checkbox | URL param | body dataset |
|---|---|---|
| Highlight changes | `mepHighlight=true` | `data-mep-highlight` |
| Other Fragments | `otherHighlight=true` | `data-other-highlight` |
| CaaS highlight | `mepCaasHighlight=true` | `data-mep-caas-highlight` |
| MAS highlight | `mepMasHighlight=true` | `data-mep-mas-highlight` |
| Turn off preview button | `mepButton=off` | — |
| Manifest Parameters | bare `mep` (no manifest values) | — |
| LCP Img Check | bare `meplcp` | — |
| Region/market spoofer | `akamaiLocale=<code>` and, for supported countries, `mboxOverride.browserIp=<ip>` (+ `mepMasMarket=true`) | — |

**LCP Img Check (`meplcp`)** works only when preview mode is active. Before
manifests apply, Milo clones the first section (`body > main > div`) and keeps
a copy of the loaded experiments. After personalization it lazy-loads
`mep-lcp-check.js` to compare LCP images. That module is not in the bundled
snapshot, so do not describe its report format; treat it as a preview
diagnostic, not a production behavior change.

Clicking **Preview** navigates to that URL, so the chosen experiences and
toggles are locked in (and shareable). `?mep=off` turns off the `?mep`
experience overrides (in the bundled source it skips injecting mep-param
manifests; a broader "disable MEP for QA" gate, if any, is applied upstream of
this module).

The reverse direction is `parseMepParam()` in `personalization.js`: it splits
`?mep` on `---` then `--` into `{ manifestPath: variant }` and stores it as
`config.mep.variantOverride`, which `getPersonalizationVariant` honors before any
audience matching — that's how a forced experience wins.

A forced variant also wins over manifest-level gates. Consent gating and
`manifest-country-restriction` force Default only through `overrideVariant`,
which never replaces an existing override, and a forced manifest loads even
when disabled. So a `?mep` preview can show an experience that
consent-declined or out-of-country visitors will not receive. To QA those
gates, load the page **without** a forced variant for that manifest, with the
intended consent state and spoofed country. Row-level page/country filters
still apply to forced variants.

### A manifest appears on the wrong page after previewing

**Check the URL before changing production targeting.** A nonempty
`mep=<path>--<variant>` parameter can load a manifest even when the page's
normal metadata/promo sources do not attach it. If that parameter is carried
to another page or locale, it can preview the same manifest there. The
manifest's row page/country filters still apply.

Compare these URLs, preserving unrelated query parameters as needed:

```text
/de/example/tool?mep=%2Fexample%2Ftool.json--all
/de/example/tool?mep
/de/example/tool
```

The first loads/forces the preview manifest. Bare `?mep` shows the panel
without forcing a manifest list; the clean URL tests normal delivery.
`mepButton=off` only hides the UI: it does **not** clear forced experiences.
Remove the nonempty `mep` value and reload before deciding the page has a
production geo/audience leak. If it persists on the clean URL, inspect the
normal metadata, promo/Target sources, filters, and qualification.

**Verify:** compare the selected experiences and source on the forced and
clean URLs, then use bare `?mep` plus Highlight Changes for normal-delivery QA.
Source: `combineMepSources`, `parseMepParam`, and
`getPersonalizationVariant` in `assets/source/personalization.js`.

## How "Highlight Changes" works

MEP tags every element it changes as it applies commands. `addIds` (in
`personalization.js`) sets the data attributes — `data-manifest-id` /
`data-manifest-display` (`"<manifestId>: <path>"`) and, for Target,
`data-adobe-target-testid` — while the command handlers add the CSS classes
(`createFrag`/`createContent`): a `replace` adds **both** `p13n-replaced` and
`p13n-deleted`, a `remove` adds `p13n-deleted`. **These tags are only written in
preview mode**
(`if (!config.mep?.preview) manifestId = false`), so a plain prod page has
nothing to highlight. Turning on highlight sets `body[data-mep-highlight='true']`,
and `mep-overlay-highlight.css` scopes its MEP rules under that flag — so one attribute lights
up (or clears) every tagged element at once, with **no re-render**, which is why
it's instant.

### Color coding & badges (from `mep-overlay-highlight.css`)

Each change type gets a distinct dashed outline color and a `::before` badge:

| Attribute on the element | Outline color | Badge label | Meaning |
|---|---|---|---|
| `data-manifest-id` | cyan `#0097a7` | `data-manifest-display` | content changed/inserted/replaced by a manifest |
| `data-code-manifest-id` | purple | `MEP Code: <id>` | change applied by block code (`useBlockCode`) |
| `data-removed-manifest-id` | red | `MEP Removed: <id>` | content a manifest removed |
| `data-mep-lingo-roc` | green | `MEP Lingo: <val>` | localized (ROC) result |
| `data-mep-lingo-fallback` | amber | `MEP Lingo Fallback: <val>` | localization fell back to default |
| `data-fragment-default` (via the separate Other Fragments toggle) | blue-gray `#455a64` | `Other Fragment: <display>` | default fragment location |
| `main[data-manifest-id]` | teal | `page: <id>` | whole-page `replacePage` |

Notable behavior: **removed content is hidden normally but revealed while
highlight is on** (`body:not([data-mep-highlight='true']) [data-removed-manifest-id]
{ display: none }`), so you can see what a manifest took away, outlined in red.

### The sibling highlighters

Several toggles reuse the same body-flag + CSS pattern, each with its own flag:
`Other Fragments` (`data-other-highlight`), `CaaS highlight`
(`data-mep-caas-highlight`), and `M@S highlight` (`data-mep-mas-highlight`). The
CaaS and M@S ones additionally inject clickable **badges** via MutationObservers:
- **CaaS** (`data-caas-block`) → "Edit in CaaS Configurator"; per-card a
  `🔗 caas-market:` (green) or `🔗 caas-lang:` (amber) badge.
- **MAS / merch** (`data-mas-block`, `<merch-card>`, `[data-wcs-osi]`) → "Edit
  Collection in M@S Studio" (collection badge) / "Edit Card" (card action),
  "View in OST", and "Copy Fragment ID", plus a market chip flagging
  card-vs-page market **mismatches**.

## Region / market spoofer

Dropdowns write **`?akamaiLocale=<code>`** to simulate Milo's detected country
(for `countryip(...)` audiences and market-priced commerce). For supported
countries, the preview also writes **`mboxOverride.browserIp=<ip>`** so Target
uses the same country for IP-based geo-fencing. A Lingo region select simulates
localization region. M@S market spoofing adds `mepMasMarket=true` to persist
across reloads.

## Shared with the MMM report

`mep-next.js` powers the **MMM** report (a table of pages and the manifests
seen on them). It calls a data API (`API_URLS`: `get-pages`, `get-page`,
`save-mep-call`, `get-report`); `saveToMmm()` records each preview visit, which
is where the panel's **Last Seen** values and the MEP-Target inactivity data come
from.

## URL parameter cheat sheet

| param | effect |
|---|---|
| `?mep` | enable preview mode (UI still requires authentication); with no value, no manifest overrides are forced |
| `?mep=off` | turn off the `?mep` experience overrides |
| `?mep=<path>--<variant>---…` | force specific experiences per manifest |
| `mepButton=off` | hide the button (overrides still apply) |
| `mepHighlight=true` | outline changed elements |
| `otherHighlight=true` | highlight default fragment locations in the current drawer |
| `mepCaasHighlight=true` | show CaaS edit badges |
| `mepMasHighlight=true` | show M@S/commerce edit badges + market chips |
| `akamaiLocale=<code>` | spoof Milo's detected country/market |
| `mboxOverride.browserIp=<ip>` | align Target's IP-based geo-fencing with the spoofed country |
| `mepMasMarket=true` | persist the M@S market spoof across reloads |
| `meplcp` | preview-only LCP image check (see below) |
| `?instant=<iso-date>` | simulate "now" (for promo scheduling windows); end it with `Z` (GMT, like schedule bounds) or it is read as browser local time; a raw `+hh:mm` offset decodes to a space (invalid date, promo always on), so write `%2B` |

## Limitations

The panel lists manifests/Target activities actually being **served**; it cannot
show a Target activity that is deliberately serving **no** experience to the
current audience.
