# AI Agent Instructions for Plugboard Models

This file gives AI coding agents a shared set of instructions for building Plugboard models. Keep the guidance tool-agnostic so it works well with Claude, Gemini, Codex, GitHub Copilot, and other agents that read `AGENTS.md`.

## Core modeling principles

1. **Model the real system explicitly.** When planning a process, split the logic into separate Plugboard `Component`s that map to the real-world entities or stages in the problem. For example, a production line with three machines should normally be represented by three machine components, not one monolithic component.
2. **Prefer serialisable component arguments.** Component constructor arguments should usually be plain serialisable values such as strings, numbers, booleans, lists, dictionaries, or other YAML-friendly structures so the same model can be defined and run from YAML.
3. **Reuse built-in components first.** Before creating a custom component, check `plugboard.library` for an existing component that already matches the need.
4. **Ask clarifying questions early.** If the real-world workflow, data flow, stopping condition, or tuning goals are unclear, ask the user before implementing.

## Recommended workflow

Use this sequence when helping a user plan, implement, and run a Plugboard model:

1. **Plan the model**
   - Identify the real-world entities, stages, or responsibilities that should become separate components.
   - Define the process inputs, outputs, parameters, events, and stopping conditions.
   - Describe the data flow between components, including any feedback loops.
   - Prefer designs that can be exported cleanly to YAML.
2. **Implement components**
   - Use `plugboard.library` components where possible.
   - Create custom components only for domain-specific behavior that is not already available.
   - Keep component arguments serialisable unless there is a strong reason not to.
3. **Assemble the process**
   - Unless the user asks otherwise, prefer `LocalProcess`.
   - Wire components together with connectors or events.
   - Check for circular loops and resolve them with explicit initial values where needed.
4. **Export, visualise, and run**
   - Prefer producing a YAML configuration when the user wants repeatable runs, CLI execution, diagrams, or tuning.
   - Use `plugboard process diagram` for diagrams and `plugboard process run` for execution when working from YAML.

## Skill files

Additional task-specific instructions are available in a style-specific skills directory. Depending on the setup, look under one of:

- `./.agents/skills/`
- `./.github/skills/`
- `./.claude/skills/`

When a user asks for one of these tasks, read the matching `SKILL.md` file and follow it:

- `create-yaml-config/SKILL.md`
- `process-diagram/SKILL.md`
- `run-process-scenario/SKILL.md`
- `configure-tune/SKILL.md`

## Planning a model

When planning a Plugboard model, include:

- the process inputs and outputs
- the components needed for each part of the workflow
- the inputs, outputs, events, and parameters for each component
- the connectors or event flows between components
- any feedback loops, initial values, and completion signals

Prefer plans where each component has a clear responsibility that matches the user's domain language.

## Implementing components

Always check whether the functionality already exists in `plugboard.library`. Common examples include:

- `FileReader` and `FileWriter` for CSV or parquet I/O
- `SQLReader` and `SQLWriter` for SQL I/O
- `LLMChat` for standard LLM interactions

### Using a built-in component

```python
from plugboard.library import FileReader

data_loader = FileReader(name="input_data", path="input.csv", field_names=["x", "y", "value"])
```

### Creating a custom component

Custom components should inherit from `plugboard.component.Component`. Add helpful structured logging with `self._logger` where appropriate.

```python
import typing as _t
from plugboard.component import Component, IOController as IO
from plugboard.schemas import ComponentArgsDict

class Offset(Component):
    """Adds a constant offset to an input value."""

    io = IO(inputs=["a"], outputs=["x"])

    def __init__(
        self,
        offset: float = 0,
        **kwargs: _t.Unpack[ComponentArgsDict],
    ) -> None:
        super().__init__(**kwargs)
        self._offset = offset

    async def step(self) -> None:
        self.x = self.a + self._offset
```

If a component is a source of new data into the model, it should await `self.io.close()` when it has finished producing values so the `Process` can shut down cleanly.

```python
class Iterator(Component):
    io = IO(outputs=["x"])

    def __init__(self, iters: int, **kwargs: _t.Unpack[ComponentArgsDict]) -> None:
        super().__init__(**kwargs)
        self._iters = iters

    async def init(self) -> None:
        self._seq = iter(range(self._iters))

    async def step(self) -> None:
        try:
            self.x = next(self._seq)
        except StopIteration:
            self._logger.info("Iterator exhausted", total_iterations=self._iters)
            await self.io.close()
```

## Assembling a process

Prefer `LocalProcess` unless asked otherwise. The next two snippets are assembly fragments. Supply the missing `Random`, `Scale`, `Sum` and `MyComponent` definitions before using them.

```python
from plugboard.connector import AsyncioConnector
from plugboard.library import FileWriter
from plugboard.process import LocalProcess
from plugboard.schemas import ConnectorSpec

connect = lambda src, tgt: AsyncioConnector(spec=ConnectorSpec(source=src, target=tgt))

process = LocalProcess(
    components=[
        Random(name="random", iters=5, low=0, high=10),
        Offset(name="offset", offset=10),
        Scale(name="scale", scale=2),
        Sum(name="sum"),
        FileWriter(name="save-output", path="results.csv", field_names=["input_value", "output_value"]),
    ],
    connectors=[
        connect("random.x", "save-output.input_value"),
        connect("random.x", "offset.a"),
        connect("random.x", "scale.a"),
        connect("offset.x", "sum.a"),
        connect("scale.x", "sum.b"),
        connect("sum.x", "save-output.output_value"),
    ],
)
```

Check for circular loops when defining connectors. Resolve them with `initial_values` on a component within the loop when needed.

```python
my_component = MyComponent(name="test", initial_values={"x": [False], "y": [False]})
```

## Event-driven models

Plugboard can also model workflows with events. Events are useful for conditional workflows, alerts, state transitions, or any interaction where data connectors are not the best fit.

Define a unique class-level `type` on each `Event` subclass. Use a Pydantic model for structured data. Combine the following blocks in order with the `Iterator` class and its imports from the custom component example above.

```python
from pydantic import BaseModel
from plugboard.events import Event

class MyEventData(BaseModel):
    some_value: int
    another_value: str

class MyEvent(Event):
    type: _t.ClassVar[str] = "my_event"
    data: MyEventData
```

Components can emit events with `self.io.queue_event()` or by returning them from an event handler.

```python
from plugboard.component import Component, IOController as IO

class MyEventPublisher(Component):
    io = IO(inputs=["some_input"], output_events=[MyEvent])

    async def step(self) -> None:
        event_data = MyEventData(some_value=42, another_value=f"received {self.some_input}")
        self.io.queue_event(MyEvent(source=self.name, data=event_data))

class MyEventSubscriber(Component):
    io = IO(input_events=[MyEvent])

    async def init(self) -> None:
        self.received: list[MyEventData] = []

    @MyEvent.handler
    async def handle_my_event(self, event: MyEvent) -> None:
        self.received.append(event.data)
```

This terminal subscriber records each event without publishing it again.
The iterator supplies one input and then closes. Connect its field explicitly
and build the event connectors from all three components.

```python
import asyncio
from plugboard.connector import AsyncioConnector
from plugboard.process import LocalProcess
from plugboard.schemas import ConnectorSpec

async def main() -> None:
    subscriber = MyEventSubscriber(name="subscriber")
    components = [
        Iterator(name="source", iters=1),
        MyEventPublisher(name="publisher"),
        subscriber,
    ]
    field = AsyncioConnector(spec=ConnectorSpec(source="source.x", target="publisher.some_input"))
    events = AsyncioConnector.builder().build_event_connectors(components)
    async with LocalProcess(components=components, connectors=[field, *events]) as process:
        await process.run()
    print([data.another_value for data in subscriber.received])

if __name__ == "__main__":
    asyncio.run(main())
```

Expect `['received 0']`. To update an existing project, run `plugboard ai init`
in an empty directory and merge the revised examples into your local `AGENTS.md`.
The command preserves existing guidance files.

## Exporting and running models

Save a process configuration for reuse:

```python
process.dump("my-model.yaml")
```

Run the saved model from the CLI:

```sh
plugboard process run my-model.yaml
```

## Resources

- **Library Components**: `plugboard.library`
- **Component Base Class**: `plugboard.component.Component`
- **Process Types**: `plugboard.process`
- **Event System**: `plugboard.events`
- **API Documentation**: https://docs.plugboard.dev
