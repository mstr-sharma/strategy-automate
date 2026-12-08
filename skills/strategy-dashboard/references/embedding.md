# Embedding a built dashboard with external controls

Notes from embedding a spec-built dashboard in a portal page with the Embedding SDK (`{library}/javascript/embeddinglib.js`)
and driving it from the page's own page tabs, filter controls and a calendar picker. Verified 2026-12-04 on Library
11.6.1000. Payload shapes were read from the SDK's own validators and confirmed live.

## What works

| Need | Call |
|---|---|
| Sign in without a login screen | `enableCustomAuthentication: true`, `customAuthenticationType: CustomAuthenticationType.IDENTITY_TOKEN`, `getLoginToken()` returning a token the host's server minted with `POST /api/auth/identityToken` |
| Size the frame | `containerWidth: '100%'`, `containerHeight: '100%'` (the default is a fixed 800 x 600 px) |
| Hide Library's chrome | `navigationBar: { enabled: false }`, `filterFeature: { enabled: true, edit: false, summary: false }` |
| Open on a page | `url: {library}/app/{project}/{dashboard}/{pageKey}` (page keys look like `K53--K46`) |
| Pages for tabs | `getChapterList()` -> `chapter.getPageList()` -> `{ name, nodeKey }`; `navigateToPage(getPageByNodeKey(key))` |
| Page changed | `EventType.ON_PAGE_SWITCHED` delivers `{ key }`; `ON_PAGE_LOADED` fires after the page has rendered |
| Filter elements for controls | `getFilterList()` -> `{ filterName, filterKey, filterType, filterDetail: { items: [{ name, value, selected }] } }`. Types seen: `attributeSelector`, `attributeSearchSelector` (search box: no items), `calendar` (`from`, `to`, `minDate`, `maxDate` as MM/DD/YYYY). Right after `create()` the item lists can be empty: ask again |
| Filters at open | `create({ filters: [{ name | key, selections: [{ name | id }] }] })`. Date elements are named `M/D/YYYY`. Filters travel in the iframe URL, so a long list (hundreds of dates) never loads |

## What did not work on this build

- **In-place filter calls.** `filterSelectMultiAttributes({ filterInfo: { key }, selections: [{ value }] })`,
  `filterClear`, `filterClearAll` and `filterSetDateRange({ filterInfo: { key }, date: { from, to } })` (MM/DD/YYYY)
  each applied the filter on the server and then left the embedded dashboard at "Rendering dashboard" with
  `Cannot read properties of null (reading 'getState')`. Same result on a hand-built dashboard, with and without custom
  authentication, with and without `persistViewState: false`, with one call at a time. Library's own filter panel inside
  the embed, and `create({ filters })`, were fine. Workaround: the host owns the selections and re-opens the dashboard
  with `create({ filters })` on the current page (open the new frame under the old one and swap, so the card never blanks).
- **A calendar (date qualification) filter cannot be set at open.** `create({ filters })` takes element selections only.
  For a host-side date picker, put the date in the panel as an element filter (`"style": "search_box"`) and send the days.
- **`persistViewState: false` did not isolate sessions.** Filters from one embedded session showed up in the next, and
  survived a new login, because Library saves a per-user view. Reset it server-side before each open, as Library's Reset
  button does: `POST /api/dossiers/{id}/instances` with `{"persistViewState": true, "bookmarkInfo": {"resetManipulation": true}}`,
  then `DELETE /api/documents/{id}/instances/{mid}`. This matters most when viewers share a service user.

## Prerequisites on the Library

Embedding must be allowed for the host origin and the session cookies must be `SameSite=None; Secure` (Library Admin ›
Security). Browsers that block third-party cookies need the host and Library on the same site.
