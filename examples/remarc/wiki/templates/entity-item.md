---
title: <Item title (BBC description, short form)>
created: YYYY-MM-DD
updated: YYYY-MM-DD
type: entity
tags: [item, decade:1950s, theme:people, media:video, vlc-colour:colour, vlc-setting:studio]
sources: [raw/sources/<item_id>.md]
confidence: medium
item_id: <item_id>
decade: <ground truth decade>
theme: <ground truth theme>
vlc_decade: <frame-level VLM consensus decade>
vlc_theme: <frame-level VLM consensus theme>
---

# <item_id>

**BBC item:** [<item_id>](https://archive-downloader.bbcrewind.co.uk/remarc/<item_id>)
**Catalogue:** <decade> · <theme> (BBC ground truth)
**VLM says:** <vlc_decade> · <vlc_theme> · <colour> · setting <setting>

## Official record

> <BBC official description, verbatim>
> — bbc.co.uk, Reminiscence Archive, © BBC

## VLM record

<One short paragraph: what the models saw across the shots; frame
descriptions in their own words, clip summary, shot scales.>

- Shot 1 (<timecode>): <describe>, scale <scale>
- Shot 2 (<timecode>): <describe>, scale <scale>
- Clip summary: <two-sentence summary>

## Discrepancy

<None — VLM agrees with the catalogue. OR: the VLM places this item in
the <X>s / under <theme> while the BBC catalogues it as <decade> / <theme>.
Note which frames drove the prediction and why it may be wrong (e.g. the
item shows a re-broadcast, the technology visible dates it differently).>

## Related

- Theme: [[concepts/themes/<theme-lowercase>]]
- Decade: [[concepts/decades/<decade-lowercase>]]
- <People/events: [[entities/people/<slug>]], [[entities/events/<slug>]]>
