<p align="center">
  <img src="assets/juku-wordmark-light.png#gh-light-mode-only" width="300" alt="Juku">
  <img src="assets/juku-wordmark-dark.png#gh-dark-mode-only" width="300" alt="Juku">
</p>

<p align="center"><em>An unforgiving agent driven tutor.</em></p>

---

Given a topic, an agent researches it, builds a basics-to-expert course, then teaches and grills you relentlessly. Uses [FSRS](https://pypi.org/project/fsrs/) for spaced repetition.

## Setup

```bash
./setup.sh
```

Creates the `juku` conda env and installs the package into it. Please make sure that you have `conda` installed.

## Use

Talk to your agent naturally. Here are some examples:

To build a course:

> ```>``` I want to learn about digital signal processing.  
> ```>``` I'd like to start a course on music theory.

To resume a course or quiz yourself:

> ```>``` Quiz me on digital signal processing.  
> ```>``` Let's resume music theory.

Lessons open as self-contained HTML files.

## Under the hood

- **`juku`** &mdash; a small Python package (course state, FSRS scheduling, a CLI). The agent drives everything
- **Skills** &mdash; `learn-create` and `study`, thin wrappers over the agent-neutral playbooks in [`docs/playbooks/`](docs/playbooks). Other agents start from [`AGENTS.md`](AGENTS.md).
## License

[MIT](LICENSE)
