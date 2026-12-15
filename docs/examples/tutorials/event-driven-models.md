---
tags:
  - events
---
In a `LocalProcess`, `run()` starts a run loop for each component. They can
advance independently as data arrives. Only an explicit call to
`LocalProcess.step()` schedules a single step for each component and waits for
all of them. To model synchronised ticks, supply a clock input or wire the
data dependencies needed for each tick.

Events let us trigger work only when something interesting happens, such as
a measurement crossing a threshold.

## Event-based model

Each random draw at or above `0.8` triggers a `HighEvent`. Each draw at or
below `0.2` triggers a `LowEvent`. Values between the two trigger neither.
The dotted lines show how `FindHighLowValues` sends events to `CollectHigh`
and `CollectLow`. Each collector feeds a separate CSV file.

```mermaid
flowchart LR
    collect-high@{ shape: rounded, label: CollectHigh<br>**collect-high** } --> save-high@{ shape: rounded, label: FileWriter<br>**save-high** }
    collect-low@{ shape: rounded, label: CollectLow<br>**collect-low** } --> save-low@{ shape: rounded, label: FileWriter<br>**save-low** }
    random-generator@{ shape: rounded, label: Random<br>**random-generator** } --> find-high-low@{ shape: rounded, label: FindHighLowValues<br>**find-high-low** }
    low_event@{ shape: hex, label: LowEvent } -.-> collect-low@{ shape: rounded, label: CollectLow<br>**collect-low** }
    high_event@{ shape: hex, label: HighEvent } -.-> collect-high@{ shape: rounded, label: CollectHigh<br>**collect-high** }
    find-high-low@{ shape: rounded, label: FindHighLowValues<br>**find-high-low** } -.-> high_event@{ shape: hex, label: HighEvent }
    find-high-low@{ shape: rounded, label: FindHighLowValues<br>**find-high-low** } -.-> low_event@{ shape: hex, label: LowEvent }
```

## Defining events

First we need to define the events that are going to get used in the model. Each event needs a name, in this case `"high_event"` and `"low_event"` and a `data` type associated with it. Use a [Pydantic](https://docs.pydantic.dev/latest/) model to define the format of this `data` field.

```python
--8<-- "examples/tutorials/005_events/hello_events.py:events"
```

## Building components to create and consume events

A finite source signals the end of its stream so that consumers can finish.

In this example, our `Random` component will drive the process by generating input random values. The Python and YAML examples both set `seed=42` to generate the same sequence on each run. Omit the seed to try a different sequence each time. When it has completed `iters` iterations, we call `self.io.close()` to stop the model, causing other components in the model to shutdown.

```python
--8<-- "examples/tutorials/005_events/hello_events.py:source-component"
```

Next, we will define `FindHighLowValues` to identify high and low values in the stream of random numbers and publish `HighEvent` and `LowEvent` respectively.

```python
--8<-- "examples/tutorials/005_events/hello_events.py:event-publisher"
```

1.  See how we use the [`IOController`][plugboard.component.IOController] to declare that this [`Component`][plugboard.component.Component] will publish events.
2.  Use `self.io.queue_event` to send an event from a [`Component`][plugboard.component.Component]. Here we are sending the `HighEvent` or `LowEvent` depending on the input value.

Finally, we need components to subscribe to these events and process them. Use the `Event.handler` decorator to identify the method on each [`Component`][plugboard.component.Component] that will do this processing.

```python
--8<-- "examples/tutorials/005_events/hello_events.py:event-consumers"
```

1.  Specify the events that this [`Component`][plugboard.component.Component] will subscribe to.
2.  Use this decorator to indicate that we handle `HighEvent` here...
3.  ...and we handle `LowEvent` here.

!!! note
    In a real model you could define whatever logic you need inside your event handler, e.g. create a file, publish another event, etc. Here we just store the event on an attribute so that its value can be output via the `step()` method.

## Putting it all together

When building a local process in Python, create both the field connectors and
the event connectors. This is the body of `main()` in `hello_events.py`.

```python hl_lines="15 19"
--8<-- "examples/tutorials/005_events/hello_events.py:main"
```

1.  Field connectors carry the random draws and the collectors' outputs.
2.  The [`ConnectorBuilder`][plugboard.connector.ConnectorBuilder] matches declared event types to create the event connectors. Pass both lists to `LocalProcess`.

The YAML version lists only the field connectors under
`plugboard.process.args.connectors`. `ProcessBuilder` creates event connectors
automatically for supported connector types. It skips `RayConnector`, which
does not support event-based models.

From `examples/tutorials/005_events`, run `python hello_events.py` or
`plugboard process run model.yaml`. In one run with seed 42, both CSV files
started with a header followed immediately by a value. Here are the results
with the first values rounded to five decimal places.

| File | Data rows | First value |
| --- | ---: | ---: |
| `high.csv` | 9 | 0.89218 |
| `low.csv` | 12 | 0.02501 |

A draw between the thresholds produces no placeholder rows. Each handler
updates a single `latest_event` attribute. If several events reach a collector
in one batch, multiple handlers can update that attribute before the next
`step()` emits its value. Treat the rows as samples of collector state, without
assuming one row per event or per random draw.
