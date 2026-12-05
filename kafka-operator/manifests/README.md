# Kafka

Create Kafka topics and stream events between applications in your Tangram
workspace. The app manages one Kafka cluster, named `kafka`, including brokers,
topics, users and access controls.

## Create a cluster and topic

1. Install Kafka from App Hub and choose **Initialize cluster**.
2. Choose controller and broker replicas, CPU, memory and disk sizes. Controllers
   coordinate the cluster; brokers store and serve messages. Use one controller
   for a small setup or three for high availability.
3. Decide whether to enable Cruise Control for broker scale-down and an external
   listener for clients outside Kubernetes. These options and disk sizes are fixed
   at creation.
4. Wait for **Active**, then open **Topics** and create a topic, such as `clickstream`.
   Choose its partitions and replicas; the replica count must fit the broker count.
5. Connect a producer and consumer using one of the access methods below. Send a
   test event and check that the consumer receives it.

## Choose how clients connect

| Client | Connection method |
|---|---|
| Sail or Spark job in Tangram | The `kafka` catalog, using the job's service account. |
| Kafka client with a Tangram token | Tangram-native listener, port `9095`, using SASL/OAUTHBEARER. |
| In-cluster client with Kafka credentials | SCRAM listener, port `9092`. |
| Client outside Kubernetes | External listener, port `9094`; enable it during cluster creation. |
| Browser sending events | A write-only ingestion key and the public ingest URL. |

A listener is an address/port through which clients connect. Use the cluster's
connection details rather than guessing a broker address.

## Read a topic from Sail or Spark

1. Register a Tangram SQL data catalog for this app, for example `kafka`.
2. Grant the reading application's service account the Kafka cluster's `client`
   role and the topic's `reader` role.
3. Read the topic in the application's script:

   ```python
   events = (
       spark.readStream.option("startingOffsets", "earliest")
       .table("kafka.kafka.clickstream")
   )
   ```

The name is `<catalog>.<cluster>.<topic>`. This creates a streaming DataFrame;
start a streaming sink to process it. See the Sail or Spark streaming guide for a
complete pipeline. For JSON messages, decode the `value` column before using its
fields. Avro decoding differs between engines; follow the engine's guide.

Writing to a topic requires its `writer` role. The catalog itself is read-only;
Kafka output uses the engine's Kafka sink.

## Send browser events

Create a topic ingestion key and use the app's public ingest endpoint. This key
permits writes without granting the browser access to the rest of your workspace.
See the [browser ingestion guide](#browser-event-ingestion-mixpanel-style) for the URL, event
format, origin restrictions and a JavaScript example.

## Manage and troubleshoot

- Use topic settings to increase partitions or change supported configuration.
- Broker scale-down needs Cruise Control enabled at creation.
- For a denied Tangram connection, check cluster `client` and topic `reader`/`writer`
  grants on the account used by the client.
- For an unreachable cluster, check listener choice, network access and cluster status.
- Rack awareness and NodePort listeners are not supported.

See [operations and client configuration](#what-you-get) for lifecycle
states, credentials and the full Tangram-token client settings.

## What you get

- **One Kafka cluster per workspace deployment** (fixed name `kafka`): a controller node pool
  (1 or 3 replicas, KRaft quorum) and a broker node pool, each with per-pod CPU/memory and
  persistent disks. Creation is asynchronous — poll the cluster until it reaches `Active`
  (`Creating → InstallingOperator → DeployingKafka → Active`).
- **Topics** managed declaratively (`KafkaTopic` custom resources reconciled by the Strimzi Topic
  Operator): create with partitions/replicas/config, grow partitions, update config, delete.
- **Users** with SCRAM-SHA-512 credentials (`KafkaUser` custom resources): an admin user is created
  with the cluster, further users on demand; credentials are materialized by the User Operator and
  surfaced only through the authorized credentials actions.
- **Scale** the broker pool. Scale-down requires Cruise Control (opt-in at creation), which
  auto-rebalances partitions off removed brokers.
- **Connectivity**: an in-cluster SCRAM listener (port 9092) always; an external LoadBalancer
  listener (port 9094) when `exposeExternalListener` is set.
- **Tangram-native access (port 9095)**: clients authenticate with their own Tangram auth token
  over SASL/OAUTHBEARER — no Kafka credentials needed — and topic reads/writes are authorized by
  Tangram IAM (`Topic#Read` / `Topic#Write` grants on the topic resources). Brokers introspect
  tokens against the app service and enforce decisions through a custom authorizer baked into the
  broker image; sessions re-authenticate periodically so revoked/expired tokens age out.

  Client config (the token is a Biscuit, not a JWT — both `oauth.access.token.is.jwt=false` and the
  strimzi client login callback are required):

  ```properties
  security.protocol=SASL_PLAINTEXT
  sasl.mechanism=OAUTHBEARER
  sasl.login.callback.handler.class=io.strimzi.kafka.oauth.client.JaasClientOauthLoginCallbackHandler
  sasl.jaas.config=org.apache.kafka.common.security.oauthbearer.OAuthBearerLoginModule required \
    oauth.access.token="<TANGRAM_TOKEN>" oauth.access.token.is.jwt="false" ;
  ```

## Data catalog and Spark

The cluster is the database level of the app's data catalog and its topics are datasets: register a data
catalog for this app (e.g. `kafka`) and topics are named `kafka.<cluster>.<topic>`.

Spark applications and clusters of the Spark app read topics through the same name, connected for them to the
token listener with their service account's token:

```python
events = spark.readStream.option("startingOffsets", "latest").table("kafka.kafka.clickstream")
```

The service account needs the cluster's **client** role (looks up the bootstrap servers) and the topic's
**reader** role. Lineage from the topic to the tables a streaming query writes is recorded automatically.

## Limitations

The operator runs namespace-scoped with Role-only RBAC, so rack awareness and NodePort listeners
are unsupported. Controller replicas, disk sizes and Cruise Control are fixed at creation.

## Browser event ingestion (Mixpanel-style)

The app serves a public ingest endpoint authenticated ONLY by a write-only ingestion key
(create one via the Topic `CreateIngestionKey` action). The manifest declares the `ingest`
public endpoint, so the platform exposes exactly this subtree at
`https://public.<domain>/<workspace>/ai.tangram/kafka-operator/ingest/...` with managed TLS —
browser traffic must NOT go through the platform gateway (it requires platform tokens and is
the control plane).

    POST /api/v1/ingest/{cluster}/{topic}
      Authorization: Bearer <key>   (or X-Ingest-Key: <key>, or ?key=<key> for sendBeacon)
      body: {"events": [...]} | [...] | single JSON object   (application/json or text/plain)

A string `distinct_id` in an event becomes the Kafka partition key. Per-key rate limit:
2000 events/s. Origin scoping (server-side; CORS itself stays allow-all): a key created with
`allowedOrigins` only accepts requests whose `Origin` header matches, and the app setting
`ingestAllowedOrigins` provides the workspace-wide default when a key has no list of its own.
Minimal JS client:

```js
// The platform-managed public endpoint: /<workspace>/<group>/<app>/<endpointName> + the
// declared pathPrefix's remainder (pathPrefix /api/v1/ingest is stripped down to /ingest/...).
const INGEST = "https://public.example.tangram-os.com/demo/ai.tangram/kafka-operator/ingest/kafka/web-events";
const KEY = "wek_...";
const queue = [];
export function track(event, props = {}) {
  queue.push({ event, distinct_id: getUserId(), time: Date.now(), ...props });
  if (queue.length >= 20) flush();
}
function flush() {
  if (!queue.length) return;
  const body = JSON.stringify({ events: queue.splice(0) });
  fetch(`${INGEST}?key=${KEY}`, { method: "POST", body, keepalive: true });
}
setInterval(flush, 5000);
addEventListener("visibilitychange", () => {
  if (document.visibilityState === "hidden" && queue.length)
    navigator.sendBeacon(`${INGEST}?key=${KEY}`, JSON.stringify({ events: queue.splice(0) }));
});
```
