---
tags:
  - logging
  - llm
  - io
---
Plugboard's [`Component`][plugboard.component.Component] objects can run anything you can code in Python. This includes:

* Using your own or third-party Python packages;
* External calls to APIs, e.g. data sources or hosted models;
* Shell commands on your own machine, for example to execute third-party binaries that you want to integrate with.

It even ships with some pre-built components in [`plugboard.library`][plugboard.library] to help you with common tasks.

!!! info
    Plugboard was originally built to help data scientists working on industrial process simulations. Python provides a familar environment to integrate different parts of a simulation, for example combining the output of a traditional process control simulation with a machine-learning model.

In this tutorial we'll build a model to process data through an LLM and showcase some different components along the way.

## Using an LLM in Plugboard

We're going to build a model that loads rows of data from a CSV and then uses an LLM to extract information about the geographical place referred to in each row. We'll then query an API to get the latest weather for each location.

```mermaid
 flowchart LR
    llm@{ shape: rounded, label: LLMChat<br>**llm** } --> weather@{ shape: rounded, label: WeatherAPI<br>**weather** }
    llm@{ shape: rounded, label: LLMChat<br>**llm** } --> save-results@{ shape: rounded, label: FileWriter<br>**save-results** }
    load-text@{ shape: rounded, label: FileReader<br>**load-text** } --> llm@{ shape: rounded, label: LLMChat<br>**llm** }
    weather@{ shape: rounded, label: WeatherAPI<br>**weather** } --> save-results@{ shape: rounded, label: FileWriter<br>**save-results** }
```

### Before you run

For an offline introduction without credentials, try [Hello World](hello-world.md).
This tutorial requires network access and an OpenAI API key. Each run sends the
input text to OpenAI and the inferred coordinates to Open-Meteo. Model calls can
incur charges. Use non-sensitive test data.

From the repository root, install the LLM extra and enter the tutorial directory.

```shell
python -m pip install "plugboard[llm]"
cd examples/tutorials/003_more_components
```

Set `OPENAI_API_KEY` in the environment of the shell that runs the example.
Keep the key out of source files. The directory contains `hello_llm.py`,
`model.yaml` and `input.csv`. For a one-row trial, use a copy of the
directory with just these two lines in `input.csv`.

```csv
text
I'm going cycling in London
```

The following excerpts come from `hello_llm.py`, starting with its imports.

```python
--8<-- "examples/tutorials/003_more_components/hello_llm.py:imports"
```

### Loading and saving data

In previous tutorials we wrote our own components for reading/writing files. Here we are going to use the built-in [`FileReader`][plugboard.library.FileReader] and [`FileWriter`][plugboard.library.FileWriter] components. These are much more useful for building practical models, as they can access a variety of file formats both locally and in cloud storage.
```python
--8<-- "examples/tutorials/003_more_components/hello_llm.py:load-save"
```

### Sending the data to an LLM

Define the response structure at module level so both entrypoints can import it.

```python
--8<-- "examples/tutorials/003_more_components/hello_llm.py:response_structure"
```

1. The Pydantic model describes the fields expected in each structured LLM response.

Inside `main()`, pass `Location` to [`LLMChat`][plugboard.library.LLMChat].

```python
--8<-- "examples/tutorials/003_more_components/hello_llm.py:llm"
```

1. `expand_response=True` exposes `location`, `latitude` and `longitude` as separate outputs.
2. Both Python and YAML set `llm_kwargs.model` to `gpt-4o-mini`. If you choose a different model, update both files and check that it supports structured responses.

### Querying a weather API

We can now define a component to query a weather API and get temperature and wind speed for a given location.
```python
--8<-- "examples/tutorials/003_more_components/hello_llm.py:components"

--8<-- "examples/tutorials/003_more_components/hello_llm.py:weather"
```

!!! info
    See how we used `self._logger` to record log messages. All Plugboard [`Component`][plugboard.component.Component] objects have a [structlog](https://www.structlog.org/) logger on the `_logger` attribute. See [configuration](../../../usage/configuration/) for more information on configuring the logging.

`WeatherAPI` owns its HTTP client and closes it in `destroy`. HTTP status and transport failures are logged and emit `None` for both weather outputs, so a failed request cannot reuse weather from the previous location. The component decodes successful responses and indexes the JSON directly. Invalid JSON or a missing key can stop the run. It does not validate the types of the weather readings.

### Putting it all together

As usual, we can link all our components together in a [`LocalProcess`][plugboard.process.Process] and run them as follows:
```python
--8<-- "examples/tutorials/003_more_components/hello_llm.py:main"
```

Run one of the following commands from the tutorial folder. Each processes
the entire CSV and replaces `output.csv`.

```shell
python hello_llm.py
```

Or run the YAML version with the CLI.

```shell
plugboard process run model.yaml
```

Check `output.csv` for the location, temperature and wind speed. Weather
readings vary over time. A failed HTTP request leaves the two weather fields empty.

