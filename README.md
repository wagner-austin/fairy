# fairy

A personal AI fairy companion, inspired by Pixel Chix, that lives on a Raspberry Pi 4
(moonstone, a Corvis fleet node) behind a Waveshare 10.4HP-CAPQLED touchscreen: 1600x720
pixels, 20:9, landscape, a QLED (backlit LCD) panel with capacitive touch over USB.

## What it is made of

- **Art**: soft pastel watercolor plates and hand-cut paper collage objects, layered, in
  the manner of the reels repository's Lantern Dock and Copying Dusk. Every image is
  generated with Gemini, painted larger than the screen and only ever reduced to it.
- **App**: TypeScript and PixiJS, full screen on the Pi, served from the Pi itself.
- **Mind**: Goals, Planner, a hierarchical state machine (HFSM), Reflexes and Execution.
  A cloud language model may only propose actions from the fairy's typed action list; the
  state machine validates every one before it runs, and everything but conversation
  works offline.

## Status

Set up on 2026-11-22. Nothing is built yet: the art bible (`docs/ART_BIBLE.md`) comes
first, then the art pipeline, then the fairy herself. Work is tracked in board room
`fairy`.
