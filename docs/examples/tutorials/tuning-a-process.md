---
tags:
  - optimisation
---
Plugboard uses [Ray Tune](https://docs.ray.io/en/latest/tune/index.html) and
[Optuna](https://optuna.org/) to search for model parameters that maximise or minimise an output.

## Try two trials

From the repository root, install the Ray extra and run the short YAML example.
Keep `hello_tuner.py` beside the YAML file so each trial can import its components.

```sh
python -m pip install "plugboard[ray]"
cd examples/tutorials/006_optimisation
plugboard process tune model-with-tuner.yaml
```

This starts Ray and runs two trials, one at a time. Check that the result includes
`component.max-height.field.max_y`. Two trials exercise the setup and give little
evidence about the best parameter values. For a longer search run `python hello_tuner.py`
from the same directory (40 trials, up to four concurrently).

## Define a model to optimise

For each launch angle in degrees and speed in metres per second, the model evaluates
the height of a [projectile](https://en.wikipedia.org/wiki/Projectile_motion#Displacement)
at 100 horizontal positions, from 0 to 99 metres in one-metre increments.
It assumes constant gravitational acceleration of 9.81 m/s² and ignores air resistance.

```mermaid
 flowchart LR
   horizontal@{ shape: rounded, label: Iterator<br>**horizontal** } --> trajectory@{ shape: rounded, label: Trajectory<br>**trajectory** }
   trajectory@{ shape: rounded, label: Trajectory<br>**trajectory** } --> max-height@{ shape: rounded, label: MaxHeight<br>**max-height** }
```

The [`Tuner`][plugboard.tune.Tuner] maximises the largest **sampled** height in metres.
A continuous peak can fall between samples or beyond the 99 m window. Changing the
spacing or window can therefore change which trial wins. Both searches cap the launch
angle at 89° because the equation divides by the square of its cosine, which vanishes
at 90°.

### Setting up the components

We'll need the following components to implement the model above:
```python
--8<-- "examples/tutorials/006_optimisation/hello_tuner.py:components"
```

Instead of building a [`Process`][plugboard.process.Process] as we would normally do to run the model directly, we'll instead define the [`ProcessSpec`][plugboard.schemas.ProcessSpec] for the model.
```python
--8<-- "examples/tutorials/006_optimisation/hello_tuner.py:define_process"
```

## Setting up the Tuner

Next, we set up a [`Tuner`][plugboard.tune.Tuner] object by configuring the `angle` and `velocity` arguments as floating point parameters, along with constraints.

!!! info
    Plugboard supports floating point, integer and categorical variables as tunable model parameters. See the definition of [`ParameterSpec`][plugboard.schemas.ParameterSpec] for details.

When building the tuner, we also specify the number of optimisation samples and how many we will allow to run in parallel on Ray.
```python
--8<-- "examples/tutorials/006_optimisation/hello_tuner.py:run_tuner"
```

1.  Set the objective, i.e. what we want our optimisation to target. In this case it is a field  on the `max-height` component. This can be a list of objectives if you need to do multi-objective optimisation.
2.  List the tunable parameters here. The `field_type` can be `"arg"` or `"initial_value"`. This is also where you can specify constraints on the parameters.
3.  Set the number of trials to run. More trials will take longer, but may get closer to finding the true optimum.
4.  The level of concurrency to use in Ray.
5.  Whether to minimise or maximise the objective. This must be set as a list for multi-objective optimisation.

Running this code will execute an optimisation job and print out information on each trial, along with the final optimisation result.

!!! tip
    Since [Optuna](https://optuna.org/) is used under the hood, you can configure the optional `algorithm` argument on the `Tuner` with additional configuration defined in [`OptunaSpec`][plugboard.schemas.OptunaSpec]. For example, the [`storage`](https://optuna.readthedocs.io/en/stable/reference/storages.html) argument allows you to save the optimisation results to a database or SQLite file. You can then use a tool like [Optuna Dashboard](https://optuna-dashboard.readthedocs.io/en/stable/getting-started.html) to study the optimisation output in more detail.

!!! tip
    You can impose arbitrary constraints on variables within a `Process`. In your `step` method you can raise a [`ConstraintError`][plugboard.exceptions.ConstraintError] to indicate to the `Tuner` that a constraint has been breached. This will cause the trial to be stopped, and the optimisation will continue trying to find parameters that don't cause the constraint violation.

    By default, the objective is set to ±∞ (depending on the optimisation direction) when a constraint is breached. You can override this by passing an `objective_value` to `ConstraintError`:
    ```python
    raise ConstraintError("Value too high", objective_value=0.0)
    ```
    This is useful when you want violated trials to receive a specific penalty value rather than infinity.

!!! tip
    You can optimise over process parameters if you have them in your model. Set `object_type="process"` and `field_type="parameter"` when specifying your tunable parameter.

## Using YAML config

Plugboard's YAML config supports an optional `tune` section, allowing you to define optimisation jobs alongside your model configuration:
```yaml
--8<-- "examples/tutorials/006_optimisation/model-with-tuner.yaml"
```

1.  As usual, this section defines the [`Process`][plugboard.process.Process]. It can also be replaced by a path to another YAML file.
2.  This section is optional, and configures the [`Tuner`][plugboard.tune.Tuner].
3.  Parameters need to reference a type, so that Plugboard knows the type of parameter to build.

Increase `num_samples` for a longer search and `max_concurrent` to allow parallel trials.

## Advanced usage: complex search spaces

Occasionally you may need to define more complex search spaces, which go beyond what can be defined with a simple parameter configuration. For example:

*  Conditional parameters, e.g. where parameter `a` must be greater than parameter `b`; or
*  Looping, e.g. building up a list of tunable parameters that is of variable length.

These conditional search space functions are supported by Ray Tune and can be defined as described in the [Ray documentation](https://docs.ray.io/en/latest/tune/examples/optuna_example.html#conditional-search-spaces). To use such a function you will need to:

1. Setup the [`Tuner`][plugboard.tune.Tuner], defining your parameters as usual;
2. Write a custom function to define the search space, where each tunable parameter has a name of the form `"component.<name>.arg.<argument>"`, such as `component.trajectory.arg.angle`; then
3. Supply your custom function to the `OptunaSpec` algorithm configuration.

If your search space function accepts an argument named `spec`, Plugboard will pass the [`ProcessSpec`][plugboard.schemas.ProcessSpec] to it. This allows you to inspect the process definition when creating the parameter space, which is useful for example to use the process or component parameters to influence the search space.

The custom space samples integer angles from 0° through 89°. The speed ranges from `max(1, angle)` to 100 m/s. This numerical dependency illustrates Optuna’s conditional bounds. It has no physical significance.
```python
--8<-- "examples/tutorials/006_optimisation/hello_tuner.py:custom_search_space"
```

Then use this configuration to point the tuner to the `custom_space` function.
```yaml
--8<-- "examples/tutorials/006_optimisation/model-with-tuner-custom.yaml"
```

1. Define the [`Process`][plugboard.process.Process] inline, using the same components and connectors as above.
2. Add the algorithm configuration here.

Then run using `plugboard process tune model-with-tuner-custom.yaml`.
