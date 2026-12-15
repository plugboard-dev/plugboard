## Main configuration options

Plugboard reads environment variables when it creates its [settings][plugboard.utils.settings.Settings].
Set them before starting Python. A local `.env` file is ignored unless you load it explicitly.

Save this as `check_settings.py` in an empty directory with Plugboard installed in your environment.

```python
from plugboard.utils.settings import Settings

print(Settings().log_level.value)
```

In a POSIX shell with no existing log level override, these commands print `WARNING` and then `DEBUG`.
The second command changes the environment only for that invocation.

```sh
python check_settings.py
PLUGBOARD_LOG_LEVEL=DEBUG python check_settings.py
```

### Explicitly loading a .env file

For example, create a file named `.env` beside the script containing this line.

```dotenv
PLUGBOARD_LOG_LEVEL=INFO
```

Running `python check_settings.py` still prints `WARNING`. If you use uv, run the following
command from that directory with your Plugboard environment activated. Here uv loads the file
before launching Python, and the script prints `INFO`.

```sh
uv run --no-project --env-file .env python check_settings.py
```

## Logging

Logging can be configured via the following environment variables:

| Option Name                 | Description                                                    | Default Value |
|-----------------------------|----------------------------------------------------------------|---------------|
| `PLUGBOARD_LOG_LEVEL`       | Sets the logging level (e.g., `DEBUG`, `INFO`, `ERROR`)        | `WARNING`     |
| `PLUGBOARD_LOG_STRUCTURED`  | Enables JSON logging. | `True` when standard error is not a terminal (`not sys.stderr.isatty()`), otherwise `False` |
| `PLUGBOARD_IO_READ_TIMEOUT` | Time in seconds between periodic status checks during io reads | 20.0          |

Plugboard uses [structlog](https://www.structlog.org/en/stable/) as its logging library. For basic changes you can adjust the options above, but for more advanced configuration you may need to call [`structlog.configure()`](https://www.structlog.org/en/stable/configuration.html) and set the options yourself.

## Message brokers

Plugboard can make use of a message broker for data exchange between components in a distributed setting such as a Ray cluster. To allow components to connect to a broker, a connection string containing the broker url (and credentials if required) should be set in the the environment. Below are the recognised environment variables for the supported message brokers. In general, only one broker would be used per plugboard run.

| Option Name                | Description                                              | Default Value |
|----------------------------|----------------------------------------------------------|---------------|
| `RABBITMQ_URL`      | URL for RabbitMQ AMQP message broker (must include credentials if required)  | |
| `REDIS_URL`         | URL for Redis message broker (must include credentials if required)  | |

These brokers carry data *between components* within a run. To read or write records
through an external broker as part of the model itself, see
[Message Data](message-data.md).

### Message data brokers

The message data components ([`MessageDataReader`][plugboard.library.MessageDataReader] /
[`MessageDataWriter`][plugboard.library.MessageDataWriter] and their broker
implementations) take connection details as constructor arguments, falling back to the
environment below when they are not supplied:

| Option Name               | Description                            | Default Value |
|---------------------------|----------------------------------------|---------------|
| `GCP_PUBSUB_PROJECT_ID`   | GCP project for PubSub topics and subscriptions | |
| `AWS_REGION`              | AWS region for SQS and SNS clients     | |

Note that `AWS_REGION` is also read by the AWS SDK itself, so setting it affects both
Plugboard's defaults and the credential/endpoint resolution of the underlying client.

## Job ID

A job ID identifies a run's state and can also be used to route broker messages.
Normally Plugboard generates one when the state backend initializes. To supply one, set
`PLUGBOARD_JOB_ID` or pass `job_id` to the backend. Use `Job_` followed by at least eight
ASCII letters or digits, for example `Job_Demo0001`. A malformed ID raises `ValueError`.
If the environment and active context specify different job IDs, Plugboard raises
`RuntimeError`. Use distinct IDs
for independent runs so their records and messages stay separate.

### Reopening stored metadata

A persistent backend such as [`SqliteStateBackend`][plugboard.state.SqliteStateBackend]
can store job metadata and the statuses of processes and components. To inspect a job later,
keep its ID and the database file. The default in-memory backend for a local process
loses its records when discarded.

Save this example as `inspect_job.py` and run `python inspect_job.py` with
`PLUGBOARD_JOB_ID` unset. The first backend creates a job in `demo.db`. A fresh backend
opens the same file with the saved ID and prints `baseline` without receiving any metadata
from the caller.

```python
import asyncio

from plugboard.state import SqliteStateBackend


async def main() -> None:
    async with SqliteStateBackend(db_path="demo.db", metadata={"scenario": "baseline"}) as state:
        job_id = state.job_id

    async with SqliteStateBackend(db_path="demo.db", job_id=job_id) as reopened:
        print(reopened.metadata["scenario"])


if __name__ == "__main__":
    asyncio.run(main())
```

Reusing a job ID does not restart a simulation from its last step. To resume work, your
application must save and restore a consistent checkpoint covering component variables,
input positions and queued messages, or provide a way to replay them.
