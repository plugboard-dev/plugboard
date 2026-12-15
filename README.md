<table>
  <tr>
    <td width="45%" align="center" valign="middle">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/plugboard-dev/plugboard/refs/heads/main/docs/assets/plugboard-logo-dark.svg">
        <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/plugboard-dev/plugboard/refs/heads/main/docs/assets/plugboard-logo-light.svg">
        <img alt="Plugboard" src="https://raw.githubusercontent.com/plugboard-dev/plugboard/refs/heads/main/docs/assets/plugboard-logo-light.svg" width="100%">
      </picture>
      <br><br>
      <a href="https://pypi.org/project/plugboard/" aria-label="PyPI version">
        <img alt="PyPI" src="https://img.shields.io/pypi/v/plugboard?labelColor=075D7A&color=CC9C4A"></a>
      <a href="https://www.python.org/" aria-label="Python versions">
        <img alt="Python" src="https://img.shields.io/pypi/pyversions/plugboard?labelColor=075D7A&color=CC9C4A"></a>
      <a href="https://github.com/plugboard-dev/plugboard?tab=Apache-2.0-1-ov-file#readme" aria-label="License">
        <img alt="License" src="https://img.shields.io/github/license/plugboard-dev/plugboard?labelColor=075D7A&color=CC9C4A"></a>
      <a href="https://github.com/plugboard-dev/plugboard" aria-label="Typed">
        <img alt="Typed" src="https://img.shields.io/pypi/types/plugboard?labelColor=075D7A&color=CC9C4A"></a>
      <br>
      <a href="https://github.com/plugboard-dev/plugboard/actions/workflows/lint-test.yaml" aria-label="Lint and test">
        <img alt="Lint and Test" src="https://github.com/plugboard-dev/plugboard/actions/workflows/lint-test.yaml/badge.svg"></a>
      <a href="https://github.com/plugboard-dev/plugboard/actions/workflows/github-code-scanning/codeql" aria-label="CodeQL">
        <img alt="CodeQL" src="https://github.com/plugboard-dev/plugboard/actions/workflows/github-code-scanning/codeql/badge.svg"></a>
      <a href="https://codecov.io/gh/plugboard-dev/plugboard" aria-label="Codecov">
        <img alt="Codecov" src="https://codecov.io/gh/plugboard-dev/plugboard/graph/badge.svg?token=4LU4K6TOLQ"></a>
      <a href="https://docs.plugboard.dev" aria-label="Documentation">
        <img alt="Docs" src="https://github.com/plugboard-dev/plugboard/actions/workflows/docs.yaml/badge.svg"></a>
    </td>
    <td width="55%" align="center" valign="middle">
      <img alt="Plugboard demo" src="https://raw.githubusercontent.com/plugboard-dev/plugboard/refs/heads/main/docs/assets/demo.gif" width="100%">
    </td>
  </tr>
</table>

<hr>

Plugboard is an **event-driven modelling and orchestration framework** in Python for simulating and driving complex processes with many interconnected stateful components.

You can use it to **define models** in Python and **connect them together easily** so that data automatically moves between them. After running your model on a laptop, you can then scale out on multiple processors or go to a compute cluster in the cloud thanks to the integration with the [Ray](https://www.ray.io/) framework.

Some examples of what you can build with Plugboard include:

- Digital twin models of complex processes:
    - It can easily handle common problems in industrial process simulation like material recirculation;
    - Models can be composed from different underlying components, e.g. physics-based simulations, machine-learning, AI models;
- AI integrations:
    - You can feed data to/from different LLMs using Plugboard components;
    - Easily reconfigure and swap model providers for optimal performance.

## 🖋️ Key Features

- **Reusable classes** containing the core framework, which you can extend to define your own model logic;
- Support for different simulation paradigms: **discrete time** and **event based**.
- **YAML model specification** format for saving model definitions, allowing you to run the same model locally or in cloud infrastructure;
- A **command line interface** for executing models;
- Built to handle the **data intensive simulation** requirements of industrial process applications;
- Modern implementation with **Python 3.12+** based around **asyncio** with complete type annotation coverage checked with **ty**;
- Built-in integrations for **loading/saving data** from cloud storage and SQL databases;
- Built-in **LLM integrations** for building AI-augmented process models with support for multiple providers;
- **Detailed logging** of component inputs, outputs and state for monitoring and process mining or surrogate modelling use-cases.

## 🔌 Installation

Plugboard requires Python >= 3.12. Install the package with pip inside a virtual env as below.
```shell
python -m pip install plugboard
```

Optional integrations for different cloud providers can be installed using `plugboard[aws]`, `plugboard[azure]` or `plugboard[gcp]`.

Support for parallelisation and hyperparameter optimisation can be installed using `plugboard[ray]`.

Additional optional extras: `plugboard[llm]` for LLM components, `plugboard[redis]` for Redis-based connectors, `plugboard[omq]` for the pyomq backend for ZMQ connectors, `plugboard[websockets]` for WebSocket I/O, and `plugboard[gcp-pubsub]` or `plugboard[aws-messaging]` for [message data components](https://docs.plugboard.dev/latest/usage/message-data/).

## ⚡ Quickstart with AI

Start with the [Hello World tutorial](https://docs.plugboard.dev/latest/examples/tutorials/hello-world/) or follow the example below. To work with an AI coding assistant, optionally run this command in your project directory.

```shell
plugboard ai init
```

This copies a context file (`AGENTS.md`) and installs Agent Skills into `.agents/skills/` by default (or `.github/skills/` / `.claude/skills/` with `--style`) so your AI tool has Plugboard-specific guidance for structuring models, keeping component arguments YAML-friendly, exporting configs, generating diagrams, running scenarios, and setting up tuning.

Once initialised, simply open your AI tool of choice (GitHub Copilot, Cursor, Claude, etc.) and describe the model you want to build. For example:

> *"I want to simulate a production line with three machines in series. Each machine has a processing time drawn from a normal distribution and a 5% chance of failure. Model the throughput over 1000 time steps and save the results to a CSV."*

Your AI assistant will use the `AGENTS.md` context to generate working Plugboard code — components, connectors, and a runnable process — tailored to your description.

## 🚀 Usage

Create an empty folder called `hello-world` and run all commands from inside it.
Save the following code as `hello_world.py`. Component A sends integers starting
at zero to component B, which doubles each value and writes it to `b.txt`.

```python
import asyncio
import typing as _t

from plugboard.component import Component, IOController as IO
from plugboard.connector import AsyncioConnector
from plugboard.process import LocalProcess
from plugboard.schemas import ComponentArgsDict, ConnectorSpec


class A(Component):
    io = IO(outputs=["out_1"])

    def __init__(self, iters: int, **kwargs: _t.Unpack[ComponentArgsDict]) -> None:
        super().__init__(**kwargs)
        self._iters = iters

    async def init(self) -> None:
        self._seq = iter(range(self._iters))

    async def step(self) -> None:
        try:
            self.out_1 = next(self._seq)
        except StopIteration:
            await self.io.close()


class B(Component):
    io = IO(inputs=["in_1"])

    def __init__(self, path: str, **kwargs: _t.Unpack[ComponentArgsDict]) -> None:
        super().__init__(**kwargs)
        self._path = path

    async def init(self) -> None:
        self._f: _t.TextIO = await asyncio.to_thread(open, self._path, "w")

    async def step(self) -> None:
        out = 2 * self.in_1
        await asyncio.to_thread(self._f.write, f"{out}\n")

    async def destroy(self) -> None:
        await asyncio.to_thread(self._f.close)


async def main() -> None:
    process = LocalProcess(
        components=[A(name="a", iters=5), B(name="b", path="b.txt")],
        connectors=[
            AsyncioConnector(
                spec=ConnectorSpec(source="a.out_1", target="b.in_1"),
            )
        ],
    )
    async with process:
        await process.run()


if __name__ == "__main__":
    asyncio.run(main())
```

Run the script with Python.

```shell
python hello_world.py
```

Open `b.txt`. You should see five lines containing 0, 2, 4, 6 and 8.
Each run replaces the file.

### Run the same components from YAML

Save this as `model.yaml` beside `hello_world.py`. The CLI imports A and B
from that module. The main guard keeps the Python process from starting on import.

```yaml
plugboard:
  process:
    args:
      components:
      - type: hello_world.A
        args:
          name: "a"
          iters: 10
      - type: hello_world.B
        args:
          name: "b"
          path: "./b.txt"
      connectors:
      - source: "a.out_1"
        target: "b.in_1"
```

Validate the configuration and run it.

```shell
plugboard process validate model.yaml
plugboard process run model.yaml
```

The YAML sets `iters` to 10, so `b.txt` now contains ten even numbers from 0
through 18. To reproduce the five-line Python result, override the argument
on component `a` for one run.

```shell
plugboard process run model.yaml -p component.a.arg.iters=5
```

### Optional recipe for a stateless component

Save this separate example as `square.py` and run `python square.py`.
The decorated function still works as a regular Python function and prints
`4`. Use `.component()` to create an instance for a process. The input
name matches the argument and the output name matches the dictionary key.

```python
from plugboard.component import component


@component(inputs=["value"], outputs=["squared"])
def square(value: int) -> dict[str, int]:
    return {"squared": value**2}


if __name__ == "__main__":
    print(square(2)["squared"])
    transform = square.component(name="transform")
```

## 📖 Documentation

For more information including a detailed API reference and step-by-step usage examples, refer to the [documentation site](https://docs.plugboard.dev). We recommend diving into the [tutorials](https://docs.plugboard.dev/latest/examples/tutorials/hello-world/) for a step-by-step guide to getting started.

## 🐾 Roadmap

Plugboard is under active development, with new features in the works:

- Support for strongly typed data messages and validation based on pydantic.

## 👋 Contributions

Contributions are welcomed and warmly received! For bug fixes and smaller feature requests feel free to open an issue on this repo. For any larger changes please get in touch with us to discuss first. More information for developers can be found in [the contributing section](https://docs.plugboard.dev/latest/contributing/) of the docs.

## ⚖️ Licence

Plugboard is offered under the [Apache 2.0 Licence](https://www.apache.org/licenses/LICENSE-2.0) so it's free for personal or commercial use within those terms.
