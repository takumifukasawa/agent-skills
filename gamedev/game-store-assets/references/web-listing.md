# Web-only listing

For a game published as a web page (an intro page with a Play button, an "add to home screen" prompt)
and not in an app store. The exact limits belong to whatever hosts the page: read that tool's
instructions first and let them win over this table.

| Asset | Typical need | Notes |
|---|---|---|
| Screenshots | portrait 9:16, 1080x1920, 3-5 in display order | The first is seen without scrolling: make it explain the game |
| Icon | 512x512 PNG | Shown rounded on the page and the home screen; optional in many setups, but the page looks unfinished without it |
| Description | one text, about 300 characters, 2-3 short paragraphs | No separate short / full pair. The first line must work alone |
| Name | the page `<title>`, the manifest name, the heading | See "The name" in `listing-text.md` |
| Feature graphic | not needed | Skip it unless the host asks, or make one only for link previews |

If the screenshots also go into the web app manifest (Chrome's install dialog shows them): each side
320-3840 px, the long side at most 2.3 times the short one, and all of them the same aspect ratio.

## Before publishing

- Show every item in one table (name, URL, files in order, the text's first line) and get an OK.
- Look at the built page, not the dev server: the `<title>`, no dev panels, no outside requests.

## After publishing

- Open the game and the intro page and look at both. A new address can answer 404 for a minute or so,
  file by file; wait and check again before calling it broken.
- Record in the project's docs: the address, the date, the files and the text used.
