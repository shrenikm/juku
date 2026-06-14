<p align="center">
  <img src="assets/juku-wordmark-light.png#gh-light-mode-only" width="300" alt="Juku">
  <img src="assets/juku-wordmark-dark.png#gh-dark-mode-only" width="300" alt="Juku">
</p>

<p align="center"><em>An unforgiving agent driven tutor.</em></p>

---

Given a topic, an agent researches it, builds a basics-to-expert course, then teaches and grills you relentlessly. Uses [FSRS](https://pypi.org/project/fsrs/) for spaced repetition, which helps you learn for life.

## Setup

```bash
./setup.sh
```

Creates the `juku` conda env and installs the package into it. Please make sure that you have `conda` installed.

## Use

Talk to your agent naturally:

| To… | Say something like |
|------|--------------------|
| **Build a course** | *"I want to learn about digital signal processing"*, *"Start a course on music theory"* |
| **Resume / quiz** | *"Quiz me on digital signal processing"*, *"Let's resume music theory"* |

Lessons open as self-contained HTML files.

## Under the hood

- A small Python package `juku` that comes with a CLI and handles state database management and FSRS scheduling. The agent drives this completely
- Skills to create courses and study them. These are wrappers around the playbooks in [`docs/playbooks/`](docs/playbooks)

## License

[MIT](LICENSE)
