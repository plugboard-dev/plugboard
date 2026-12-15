# Message Data

Message data components read and write **records** through a pub/sub message broker,
rather than through a channel wired between components. They are the broker equivalent
of [`FileReader`][plugboard.library.FileReader] / [`FileWriter`][plugboard.library.FileWriter]:
each message carries one record, and the fields named by `field_names` become the
component's outputs (for a reader) or inputs (for a writer).

| Class | Broker | Reads from | Writes to |
|---|---|---|---|
| [`GCPPubSubDataReader`][plugboard.library.GCPPubSubDataReader] | Google Cloud PubSub | a subscription | |
| [`GCPPubSubDataWriter`][plugboard.library.GCPPubSubDataWriter] | Google Cloud PubSub | | a topic |
| [`AWSSQSDataReader`][plugboard.library.AWSSQSDataReader] | AWS SQS | a queue | |
| [`AWSSNSDataWriter`][plugboard.library.AWSSNSDataWriter] | AWS SNS | | a topic |

All four build on the [`MessageDataReader`][plugboard.library.MessageDataReader] and
[`MessageDataWriter`][plugboard.library.MessageDataWriter] base classes, which handle
connecting, reconnection with backoff, batching and acknowledgment.

## Installing

Each broker uses its own client library, supplied as an extra:

```shell
pip install "plugboard[gcp-pubsub]"     # google-cloud-pubsub
pip install "plugboard[aws-messaging]"  # aiobotocore
```

Constructing a component without its extra raises an `ImportError` naming the extra to
install.

## Reading and writing records

**Use a dedicated test subscription or queue.** Both readers acknowledge and
discard messages with a missing or different `job_id` attribute. On SQS this
deletes the message. A reader on a shared queue can remove another job's data.

The example uses both extras above. Set up [credentials](#credentials) for both
providers, set `GCP_PUBSUB_PROJECT_ID`, and create a test Pub/Sub topic called
`measurements-test` with a pull subscription called `measurements-pull`.
Create an SNS test topic, subscribe a test destination to inspect the output,
and substitute your topic ARN in the script. These calls use live cloud services
and can incur charges.

After creating the subscription, publish one record from the same GCP project.
Use the Google Cloud CLI to set the message attribute separately from the JSON
body. Putting `job_id` inside the JSON alone will not work.

```shell
gcloud pubsub topics publish measurements-test --project="$GCP_PUBSUB_PROJECT_ID" --attribute=job_id=Job_demo --message='{"x": 30, "y": 25}'
```

| Incoming attribute | Reader configured with `job_id="Job_demo"` |
|---|---|
| `job_id=Job_demo` | Consumes the record and acknowledges its batch |
| Missing | Acknowledges and discards the message without emitting a record |
| `job_id=Job_other` | Acknowledges and discards the message without emitting a record |

Run this script. The sum is 55, so look for `{"bucket": "high"}` on the SNS
destination. Both components use `chunk_size=1` so the writer can publish
without waiting for more input. Stop the process after observing the result.

```python
import asyncio

from plugboard.component import Component, IOController as IO
from plugboard.connector import AsyncioConnector
from plugboard.library import AWSSNSDataWriter, GCPPubSubDataReader
from plugboard.process import LocalProcess
from plugboard.schemas import ConnectorSpec


class Bucket(Component):
    """Turns a raw measurement into a bucketed label before it leaves the model."""

    io = IO(inputs=["x", "y"], outputs=["bucket"])

    async def step(self) -> None:
        self.bucket = "high" if self.x + self.y > 50 else "low"


async def main() -> None:
    reader = GCPPubSubDataReader(
        name="reader",
        subscription_id="measurements-pull",
        # project_id is optional; it defaults to the GCP_PUBSUB_PROJECT_ID variable
        field_names=["x", "y"],
        job_id="Job_demo",
        chunk_size=1,
    )
    bucket = Bucket(name="bucket")
    writer = AWSSNSDataWriter(
        name="writer",
        topic_arn="arn:aws:sns:eu-west-1:123456789012:measurements",
        region="eu-west-1",  # Optional; defaults to AWS_REGION
        field_names=["bucket"],
        job_id="Job_demo",
        chunk_size=1,
    )

    process = LocalProcess(
        name="measurements",
        components=[reader, bucket, writer],
        connectors=[
            AsyncioConnector(spec=ConnectorSpec(source="reader.x", target="bucket.x")),
            AsyncioConnector(spec=ConnectorSpec(source="reader.y", target="bucket.y")),
            AsyncioConnector(spec=ConnectorSpec(source="bucket.bucket", target="writer.bucket")),
        ],
    )
    async with process:
        await process.run()


if __name__ == "__main__":
    asyncio.run(main())
```

## Delivery and failure

For the record above, the reader receives the message, consumes its fields and
acknowledges the message **before** the component wrapper writes to the connectors.
Only then can the bucket component process the values and the writer publish
the result. A connector or sink failure after acknowledgment can lose the result.
There is no end-to-end delivery guarantee.

With larger batches the reader acknowledges the entire matching batch as it
consumes the final record, before writing that record to the connectors.
Earlier records might already have reached the sink. A failure before acknowledgment
can cause redelivery of those earlier records too. Use stable record IDs and
make sinks tolerate duplicates. Broker retries can also repeat publications.

## Behaviour worth knowing

- **Readers keep polling** when no messages arrive. Stop the process to end a
  continuous run. A reader also closes its stream if the broker reports that
  the source is gone. SQS returns at most ten messages per receive.
- **Writers buffer records** until `chunk_size` is reached. The SNS writer makes
  one publish call per record. With the default `chunk_size=None`, records can
  accumulate indefinitely on a continuous stream. Normal completion flushes the
  remaining buffer. Cancellation, errors or abrupt shutdown can lose buffered
  records, even when the reader has already acknowledged them.
- **Failures are retried with backoff.** Transient broker errors trigger a reconnect and
  retry; permanent errors (such as `AccessDenied`) fail immediately. Override the policy
  with the `retry_policy` argument, e.g.
  `retry_policy=RetryPolicy(max_retries=5, base_delay=0.5, max_delay=30.0)`; an empty
  poll pauses for `idle_poll_delay` seconds.
- **Encoding.** By default each record is JSON-encoded (`parse_json=True`). With
  `parse_json=False` a writer sends only the first field's value and a reader exposes the
  raw payload under a `data` field.
- **SNS fan-out is transparent.** Subscribing an SQS queue to an SNS topic delivers the
  notification envelope, which `AWSSQSDataReader` unwraps automatically; a non-object
  body is exposed under `data`.
- **Messages are scoped by `job_id`.** Writers attach the active Plugboard `job_id` as a
  `job_id` message attribute, and readers filter incoming messages by `job_id`
  (acknowledging and discarding non-matching messages). Pass `job_id=...` to override the
  active process job ID when reading messages produced by another job.

## Configuration

Connection details are passed explicitly or read from the environment (explicit arguments
always win), so the same model can target a different account or region without code
changes. The message-data components read the `GCP_PUBSUB_PROJECT_ID` and `AWS_REGION`
environment variables; see [Configuration](configuration.md#message-data-brokers) for
how these are resolved. Credentials are never configured through Plugboard — see
[Credentials](#credentials) for the mechanisms each provider picks up.

## Credentials

Plugboard never configures, stores or refreshes credentials itself: the broker client
libraries resolve them from your environment, so authenticate **before** starting a run.
The mechanisms below are picked up in the provider's own precedence order — see the
provider documentation for full details.

**AWS (SQS/SNS)** uses the
[standard credential chain](https://docs.aws.amazon.com/sdkref/latest/guide/standardized-credentials.html):

- Static keys in the environment: `AWS_ACCESS_KEY_ID` + `AWS_SECRET_ACCESS_KEY`
  (plus `AWS_SESSION_TOKEN` for temporary credentials).
- Shared credentials/config files, optionally selected with `AWS_PROFILE` — including
  IAM Identity Center (SSO) and assume-role profiles.
- The instance or container role when running on EC2/ECS/EKS.

**GCP (PubSub)** uses
[Application Default Credentials](https://cloud.google.com/docs/authentication/application-default-credentials):

- A service account key file pointed at by `GOOGLE_APPLICATION_CREDENTIALS`.
- User credentials from `gcloud auth application-default login`.
- The metadata server / Workload Identity when running on GCP infrastructure.

### Long-running jobs and expiring sessions

Credentials that renew themselves — instance/container roles, service account keys, and
ADC refresh tokens — keep working for the life of a long-running job: the client
libraries refresh them automatically as access tokens expire.

IAM Identity Center (SSO) sessions are the exception: the login token is valid only for
your organisation's configured session length (1-12 hours, commonly 8) and can only be
renewed by an interactive `aws sso login`. If a job outlives the session, the next broker
call fails; the component retries with backoff — each reconnect re-runs credential
resolution, which heals any provider that can refresh — and then fails with the
provider's own error rather than a synthetic one. Prefer a non-interactive credential
source (static keys, an instance role, or a service account) for jobs that may run
longer than a login session.
