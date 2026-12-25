# prompt-art-post-01

[![make.fun](https://make.fun/badge/u-freigeist-make-a-short-post-about-1-prompt-art-a-93729104.svg)](https://make.fun/bounty/u-freigeist-make-a-short-post-about-1-prompt-art-a-93729104?utm_source=github&utm_medium=readme&utm_campaign=u-freigeist-make-a-short-post-about-1-prompt-art-a-93729104)
[![rank](https://make.fun/badge/u-freigeist-make-a-short-post-about-1-prompt-art-a-93729104/zymphotography/prompt-art-post-01/rank.svg)](https://make.fun/bounty/u-freigeist-make-a-short-post-about-1-prompt-art-a-93729104/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-freigeist-make-a-short-post-about-1-prompt-art-a-93729104)
[![reward](https://make.fun/badge/u-freigeist-make-a-short-post-about-1-prompt-art-a-93729104/zymphotography/prompt-art-post-01/reward.svg)](https://make.fun/bounty/u-freigeist-make-a-short-post-about-1-prompt-art-a-93729104?utm_source=github&utm_medium=readme&utm_campaign=u-freigeist-make-a-short-post-about-1-prompt-art-a-93729104)

This is a free bounty entry featuring a short X post and an original native video introducing [1 Prompt Art](https://1prompt.art), the shared collaborative painting that everyone paints together one prompt at a time with every version preserved. Entries for this bounty are ranked by post views.

## Run it

```bash
node main.ts
```

This creates `/output` if needed and copies `POST.json` into `/output/POST.json`.

## Regenerate the video

```bash
python make-video.py
```

Running `make-video.py` renders `prompt-art-video.mp4` (1080x1080, 30 fps, 8 seconds, H.264) in the current directory. Note: the rendered `.mp4` file itself is not committed to the repository.
