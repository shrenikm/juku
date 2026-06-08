<p align="center">
  <img src="assets/juku-wordmark-light.png#gh-light-mode-only" width="300" alt="Juku">
  <img src="assets/juku-wordmark-dark.png#gh-dark-mode-only" width="300" alt="Juku">
</p>

<p align="center"><em>Cram school for one &mdash; an AI professor that won't let you advance until you've truly mastered it.</em></p>

---

Name a topic. An agent researches it, builds a basics-to-expert course, then teaches and grills you relentlessly &mdash; no skipping ahead until each concept is earned, with [FSRS](https://pypi.org/project/fsrs/) spaced repetition so it lasts. You just talk; the agent runs everything else.

## Setup

```bash
./setup.sh
```

Creates the `juku` conda env and installs the package into it. Please make sure that you have `conda` installed.

## Use

Talk to your agent naturally:

- **"Build me a course on X"** to build a course
- **"Quiz me on X/ Let's resume X"* to resume a course

Lessons open as self-contained HTML; the chat is for dialogue and getting grilled.

## Under the hood

- **`juku`** &mdash; a small Python package (course state, FSRS scheduling, a CLI). The agent drives everything
- **Skills** &mdash; `learn-create` and `study`, thin wrappers over the agent-neutral playbooks in [`docs/playbooks/`](docs/playbooks). Other agents start from [`AGENTS.md`](AGENTS.md).
## License

[MIT](LICENSE)
