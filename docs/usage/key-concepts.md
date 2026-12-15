If you enjoy learning by following examples, we recommend diving straight into the [tutorials](../../examples/tutorials/hello-world/) section. All of the tutorials and demos can be found in our [Github repo](https://github.com/plugboard-dev/plugboard/tree/main/examples).

This section introduces some of the key concepts in Plugboard and how to apply them when building your own models.

## Terminology

### Components

The basic building blocks of Plugboard models are [`Component`][plugboard.component.Component] objects. Typical uses of components are:

* Loading data into and saving data out of models;
* Preparing data and/or running calculations;
* Modelling a particular physical entity, e.g. within a model of a factory production line, you might define separate components representing the conveyor belts, sensors and workstations;
* Making calls to external systems, e.g. fetching data from the internet, calling an LLM, spinning up a subprocess to run some third-party simulation software.

When implementing your own components, you will need to:

* Subclass the base [`Component`][plugboard.component.Component];
* Specify its inputs and ouputs using an [`IOController`][plugboard.component.IOController];
* Define a `step()` method the executes the main logic of your component for a single step; and
* Optionally define an `init()` method to do any required preparatory steps before the model in run.
* In the case of event based models, define custom [`Event`][plugboard.events.Event] subclasses and corresponding event handler methods decorated with `Event.handler`.

### Connectors

Data flows between components via **Connectors**. You will need to use these to tell Plugboard how data should flow between your components. Your overall model might be very simple, for example:

```mermaid
graph LR;
    A(Load input data)-->B(Process data)-->C(Save output data);
```

However Plugboard supports much more complex model structures, including looping and branching:

```mermaid
graph LR;
    A(Load data)-->B(Simulate process);
    B(Simulate process)-->C(Process controller);
    C(Process controller)-->B(Simulate process);
    B(Simulate process)-->D(Record output);
    C(Process controller)-->D(Record output);
    A(Load data)-->D(Record output);
```

Define a connector for each pair of fields you want to link. To connect events
when constructing a process directly in Python, match the declared event types
with the connector builder. Given lists of components and field connectors,
the assembly looks like this.

```python
from plugboard.connector import AsyncioConnector
from plugboard.process import LocalProcess

event_connectors = AsyncioConnector.builder().build_event_connectors(components)
process = LocalProcess(components=components, connectors=field_connectors + event_connectors)
```

In YAML, list the field connectors under `plugboard.process.args.connectors`.
`ProcessBuilder` adds event connectors for supported connector types. It skips
event wiring for `RayConnector`, which does not support event-based models.

In the [events tutorial](../examples/tutorials/event-driven-models.md), draws
`>= 0.8` trigger high events and draws `<= 0.2` trigger low events. In one
seed-42 run, `high.csv` began with 0.89218 and `low.csv` with 0.02501
(rounded). Collectors emit their latest value, so batched events can produce
a single row and there is no row for every tick.

### Processes

A **Process** manages the lifecycle of components and connectors.
`LocalProcess.run()` schedules a separate run loop for each component.
Components advance as their inputs become available. A fast source may
produce several values while a sink is still processing its first.

Calling `await process.step()` explicitly on an initialised `LocalProcess`
schedules one step per component and waits for them all to finish. A component
waiting for input can hold up that call. For a synchronised simulation, wire
the required data dependencies or supply a shared clock input to the components
that should advance once per tick.

Plugboard supports both bounded and unbounded data streams. That is to say, you can either run a model with a fixed size input data set until completion, or run a model indefinitely which will continuously process new inputs as they arrive until a shutdown signal is received.

Plugboard uses Python's **asynchronous concurrency** to schedule execution of each of the components. Don't worry if asynchronous Python is unfamiliar to you: Plugboard takes care of all the details, so that you can focus on the logic of your model.

These Process classes are currently available which can be extended with custom implementations:

* [`LocalProcess`][plugboard.process.LocalProcess] runs models in a single Python process on your computer. This is useful for initial development, and is often sufficient for models are not computationally demanding.
* [`RayProcess`][plugboard.process.RayProcess] allows you to execute components on different Python processes using the [Ray Framework](https://docs.ray.io/en/latest/). This supports parallel computation on a single machine and scales out to large-scale [compute clusters](https://docs.ray.io/en/latest/cluster/getting-started.html).

## Running models

Most models start out life in a Jupyter notebook or Python script. Later on in development you may choose to convert the Plugboard process definition to a YAML file. This allows you to:

* Separate your model code from its configuration;
* Run the model via Plugboard's CLI - see `plugboard process run --help` for details;
* Transfer your model to a cluster to take advantage of larger-scale computational resources.
