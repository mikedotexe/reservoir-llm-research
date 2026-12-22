//! Explicit HTTP-only loopback requests. No discovery, service startup, model pull,
//! proxy, redirect, retry, credentials or provider substitution is available here.
//! `installed` (0.55.0) reads one named loopback address's own inventory when a person
//! asks for it; it scans nothing and selects nothing.
use reservoir_core::{
    session::{LanguageResponse, ProviderPromptEvaluation, ProviderPromptEvaluationIssue},
    stage::{LanguageConfiguration, LanguageKind},
    sustained::ContinuousInvitation,
};
use serde::Deserialize;
use serde_json::json;
use std::{
    fmt,
    future::{poll_fn, Future},
    net::{IpAddr, Ipv4Addr, Ipv6Addr, SocketAddr},
    pin::pin,
    sync::atomic::{AtomicBool, Ordering},
    task::Poll,
    time::{Duration, Instant},
};

pub const MAXIMUM_BYTES: usize = 1_048_576;
// Older Metal writers return a history of turns. Only telemetry gets this larger budget.
const MAXIMUM_BENEATH_STATUS_BYTES: usize = 4 * 1_048_576;
pub const INVENTORY_TIMEOUT: Duration = Duration::from_secs(5);
pub const GENERATION_TIMEOUT: Duration = Duration::from_secs(60);
/// The continuous Metal writer sampled a stop before any output. Only the
/// continuous host paths can accept this as a turn without a journal.
pub const EMPTY_STOP: &str = "scope_empty_stop";
/// An idle reservoir window ended without any model evaluation.
pub const QUIET_WINDOW: &str = "scope_quiet_window";

#[derive(Clone, Debug)]
pub struct TransportError {
    pub category: &'static str,
    pub message: String,
}
impl fmt::Display for TransportError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.message)
    }
}
impl std::error::Error for TransportError {}
fn error(category: &'static str, message: impl Into<String>) -> TransportError {
    TransportError {
        category,
        message: message.into(),
    }
}
type Result<T> = std::result::Result<T, TransportError>;

/// Operational validation is deliberately stricter than inert historical records.
/// Keep the portable reader's Foundation-compatible endpoint interpretation intact.
pub fn validate_configuration(configuration: &LanguageConfiguration) -> Result<()> {
    configuration
        .validate()
        .map_err(|e| error("configuration", e.to_string()))?;
    if configuration.backend != LanguageKind::Ollama {
        return Err(error(
            "configuration",
            "Select an explicit local model configuration.",
        ));
    }
    validate_endpoint(configuration.endpoint.as_deref().unwrap_or_default())
}
/// The loopback address rule on its own, for a request that names no model.
pub fn validate_endpoint(endpoint: &str) -> Result<()> {
    let authority = endpoint.strip_prefix("http://").unwrap_or_default();
    let authority = authority.strip_suffix('/').unwrap_or(authority);
    let (host, port) = authority.rsplit_once(':').ok_or_else(|| {
        error(
            "configuration",
            "Use an explicit HTTP loopback address with a port.",
        )
    })?;
    if !matches!(host, "localhost" | "127.0.0.1" | "[::1]")
        || port.is_empty()
        || !port.bytes().all(|b| b.is_ascii_digit())
        || !matches!(port.parse::<u16>(), Ok(1..=65535))
    {
        return Err(error("configuration", "Use http://localhost:PORT, http://127.0.0.1:PORT or http://[::1]:PORT with a port from 1 to 65535 and no path, credentials, query or fragment."));
    }
    Ok(())
}

fn cancelled() -> TransportError {
    error(
        "cancelled",
        "The local model request was cancelled; no late response is accepted.",
    )
}
fn network(e: reqwest::Error) -> TransportError {
    if e.is_timeout() {
        error("timeout", "The local model request exceeded its deadline.")
    } else {
        error(
            "transport",
            format!("The configured local service could not complete the request: {e}"),
        )
    }
}

/// One private runtime per bounded request, called only on an owned backend worker.
/// Cancellation drops the socket future; it never waits for the provider to cooperate.
fn bounded<T>(
    cancel: &AtomicBool,
    timeout: Duration,
    job: impl Future<Output = Result<T>>,
) -> Result<T> {
    if cancel.load(Ordering::Acquire) {
        return Err(cancelled());
    }
    let runtime = tokio::runtime::Builder::new_current_thread()
        .enable_all()
        .build()
        .map_err(|e| error("runtime", e.to_string()))?;
    runtime.block_on(async {
        let until = Instant::now() + timeout;
        let mut work = pin!(job);
        let mut tick = pin!(tokio::time::sleep(Duration::ZERO));
        poll_fn(|cx| {
            if cancel.load(Ordering::Acquire) {
                return Poll::Ready(Err(cancelled()));
            }
            if Instant::now() >= until {
                return Poll::Ready(Err(error(
                    "timeout",
                    "The local model request exceeded its total deadline.",
                )));
            }
            if let Poll::Ready(value) = work.as_mut().poll(cx) {
                return Poll::Ready(if cancel.load(Ordering::Acquire) {
                    Err(cancelled())
                } else if Instant::now() >= until {
                    Err(error(
                        "timeout",
                        "The local model request exceeded its total deadline.",
                    ))
                } else {
                    value
                });
            }
            if tick.as_mut().poll(cx).is_ready() {
                tick.as_mut()
                    .reset(tokio::time::Instant::now() + Duration::from_millis(20));
                cx.waker().wake_by_ref();
            }
            Poll::Pending
        })
        .await
    })
}

async fn request(
    configuration: &LanguageConfiguration,
    body: Option<serde_json::Value>,
    timeout: Duration,
) -> Result<Vec<u8>> {
    request_path(configuration, body.map(|b| ("api/chat", b)), timeout).await
}
async fn request_path(
    configuration: &LanguageConfiguration,
    body: Option<(&str, serde_json::Value)>,
    timeout: Duration,
) -> Result<Vec<u8>> {
    let endpoint = configuration
        .endpoint
        .as_deref()
        .unwrap()
        .trim_end_matches('/');
    // Pin localhost resolution to loopback, regardless of host DNS/proxy configuration.
    let client = reqwest::Client::builder()
        .no_proxy()
        .redirect(reqwest::redirect::Policy::none())
        .retry(reqwest::retry::never())
        .timeout(timeout)
        .connect_timeout(timeout)
        .http1_only()
        .pool_max_idle_per_host(0)
        .resolve_to_addrs(
            "localhost",
            &[
                SocketAddr::new(IpAddr::V4(Ipv4Addr::LOCALHOST), 0),
                SocketAddr::new(IpAddr::V6(Ipv6Addr::LOCALHOST), 0),
            ],
        )
        .build()
        .map_err(network)?;
    let builder = if let Some((path, body)) = body {
        client.post(format!("{endpoint}/{path}")).json(&body)
    } else {
        client
            .get(format!("{endpoint}/api/tags"))
            .header("Accept", "application/json")
    };
    let mut response = builder.send().await.map_err(network)?;
    if response.status().as_u16() != 200 {
        return Err(error(
            "http-status",
            format!(
                "The configured service returned HTTP {}. Redirects are not followed.",
                response.status().as_u16()
            ),
        ));
    }
    if response
        .content_length()
        .is_some_and(|n| n > MAXIMUM_BYTES as u64)
    {
        return Err(error(
            "response-size",
            "The local service response exceeded one MiB.",
        ));
    }
    let mut bytes = Vec::new();
    while let Some(chunk) = response.chunk().await.map_err(network)? {
        if chunk.len() > MAXIMUM_BYTES - bytes.len() {
            return Err(error(
                "response-size",
                "The local service response exceeded one MiB.",
            ));
        }
        bytes.extend_from_slice(&chunk);
    }
    Ok(bytes)
}

#[derive(Clone, Debug)]
pub struct InventoryMatch {
    pub name: String,
    pub digest: Option<String>,
}
fn decode_inventory(bytes: &[u8], model: &str) -> Result<InventoryMatch> {
    #[derive(Deserialize)]
    struct Model {
        name: String,
        model: Option<String>,
        digest: Option<String>,
    }
    #[derive(Deserialize)]
    struct Inventory {
        models: Vec<Model>,
    }
    let inventory: Inventory = serde_json::from_slice(bytes).map_err(|_| {
        error(
            "inventory",
            "The endpoint did not return a valid model inventory.",
        )
    })?;
    let mut matches = inventory.models.into_iter().filter(|row| row.name == model);
    let found = matches.next().ok_or_else(|| {
        error(
            "missing-model",
            "The service responded, but the exact configured model name was not found.",
        )
    })?;
    if matches.next().is_some() {
        return Err(error(
            "duplicate-model",
            "The inventory contains multiple entries for the configured model.",
        ));
    }
    if found.model.as_deref().is_some_and(|name| name != model) {
        return Err(error(
            "inventory",
            "The inventory's model identities disagree.",
        ));
    }
    Ok(InventoryMatch {
        name: found.name,
        digest: found.digest,
    })
}
/// One model of a local service's inventory, as the service names it. Integers cross
/// IPC as strings.
#[derive(Clone, Debug, PartialEq, Eq, serde::Serialize)]
#[serde(rename_all = "camelCase")]
pub struct InstalledModel {
    pub name: String,
    pub digest: Option<String>,
    pub parameter_size: Option<String>,
    pub quantization: Option<String>,
    pub size_bytes: Option<String>,
}
/// At most this many inventory rows are returned.
pub const MAXIMUM_INSTALLED_MODELS: usize = 512;
fn decode_installed(bytes: &[u8]) -> Result<Vec<InstalledModel>> {
    #[derive(Deserialize)]
    struct Details {
        parameter_size: Option<String>,
        quantization_level: Option<String>,
    }
    #[derive(Deserialize)]
    struct Model {
        name: String,
        digest: Option<String>,
        size: Option<u64>,
        details: Option<Details>,
    }
    #[derive(Deserialize)]
    struct Inventory {
        models: Vec<Model>,
    }
    let inventory: Inventory = serde_json::from_slice(bytes).map_err(|_| {
        error(
            "inventory",
            "The endpoint did not return a valid model inventory.",
        )
    })?;
    // A name that could not be configured exactly (empty, padded or overlong) is left
    // out, as is a repeated one; short descriptive fields are kept only when bounded.
    let short = |value: Option<String>| value.filter(|v| !v.is_empty() && v.len() <= 64);
    let mut seen = std::collections::BTreeSet::new();
    Ok(inventory
        .models
        .into_iter()
        .filter(|row| {
            !row.name.is_empty()
                && row.name.len() <= 256
                && row.name == row.name.trim()
                && seen.insert(row.name.clone())
        })
        .take(MAXIMUM_INSTALLED_MODELS)
        .map(|row| InstalledModel {
            name: row.name,
            digest: row.digest.filter(|d| !d.is_empty() && d.len() <= 128),
            parameter_size: short(row.details.as_ref().and_then(|d| d.parameter_size.clone())),
            quantization: short(row.details.and_then(|d| d.quantization_level)),
            size_bytes: row.size.map(|n| n.to_string()),
        })
        .collect())
}
/// Every model the named loopback service lists. An inventory read only: nothing is
/// loaded, started or pulled, and no text is generated.
pub fn installed(endpoint: &str, cancel: &AtomicBool) -> Result<Vec<InstalledModel>> {
    validate_endpoint(endpoint)?;
    let configuration = LanguageConfiguration {
        backend: LanguageKind::Ollama,
        endpoint: Some(endpoint.to_owned()),
        ..Default::default()
    };
    bounded(cancel, INVENTORY_TIMEOUT, async {
        decode_installed(&request(&configuration, None, INVENTORY_TIMEOUT).await?)
    })
}
pub fn inventory(
    configuration: &LanguageConfiguration,
    cancel: &AtomicBool,
) -> Result<InventoryMatch> {
    inventory_with_timeout(configuration, cancel, INVENTORY_TIMEOUT)
}
fn inventory_with_timeout(
    configuration: &LanguageConfiguration,
    cancel: &AtomicBool,
    timeout: Duration,
) -> Result<InventoryMatch> {
    validate_configuration(configuration)?;
    bounded(cancel, timeout, async {
        let bytes = request(configuration, None, timeout).await?;
        decode_inventory(&bytes, configuration.model.as_deref().unwrap())
    })
}
/// Sent outside the messages, never tokenized. The writer can reject a
/// continuation if its currently loaded history belongs to a different run.
#[derive(Clone, Debug, PartialEq)]
pub struct InvitationTurn {
    pub kind: ContinuousInvitation,
    pub session: String,
    pub attempt_id: u64,
    pub human_note: bool,
}

fn mark_invitation(body: &mut serde_json::Value, kind: ContinuousInvitation) {
    body["one_invitation"] = json!(1);
    if kind == ContinuousInvitation::OpenPage || kind.uses_learned_memory() {
        body["open_page"] = json!(1);
    }
    if kind.uses_learned_memory() {
        body["learned_memory"] = json!(1);
    }
    if kind == ContinuousInvitation::Prime {
        body["prime_mover"] = json!(1);
    }
}

/// Learned memory and Open page have identical text. Require a writer receipt
/// for each learned turn, even a silent turn or a continuation after a cap.
/// Other invitation modes must not pick up the learned read implicitly.
fn verify_invitation_mode(
    bytes: &[u8],
    kind: ContinuousInvitation,
    human_note: bool,
    prompt: &str,
    response: &LanguageResponse,
) -> Result<()> {
    #[derive(Deserialize)]
    struct Receipt {
        learned_memory: Option<u8>,
        prime_mover: Option<u8>,
        prime_event: Option<u8>,
    }
    let prime = kind == ContinuousInvitation::Prime;
    let quiet = response.stop_reason.as_deref() == Some(QUIET_WINDOW);
    // Only an automatic request after the invitation can advance the
    // reservoir without calling the model. A capped reply continues with 3.
    let valid_event = |event: Option<u8>| {
        if !prime {
            event.is_none() && !quiet
        } else if quiet {
            event == Some(0) && !human_note && prompt.is_empty()
        } else if human_note {
            event == Some(4)
        } else if !prompt.is_empty() {
            event == Some(1)
        } else {
            matches!(event, Some(2 | 3))
        }
    };
    if !matches!(serde_json::from_slice(bytes), Ok(Receipt { learned_memory, prime_mover, prime_event })
        if learned_memory == kind.uses_learned_memory().then_some(1)
            && prime_mover == prime.then_some(1)
            && valid_event(prime_event))
    {
        return Err(error(
            "writer-mode",
            "The Metal writer did not confirm the requested memory mode for this turn.",
        ));
    }
    Ok(())
}

/// Per-request sampling. Temperature zero is greedy and sends no seed, which matches
/// every historical request body; above zero the caller supplies a reproducible seed.
#[derive(Clone, Debug, PartialEq)]
pub struct Sampling {
    pub temperature: f64,
    pub seed: Option<u64>,
    /// A frozen standing contract sent as the system message; none for every historical
    /// prompt version, so historical bodies are unchanged.
    pub system: Option<&'static str>,
    /// `think` on the request when configured; omitted for every historical body.
    pub thinking: Option<bool>,
    pub invitation: Option<InvitationTurn>,
}
impl Sampling {
    pub const GREEDY: Sampling = Sampling {
        temperature: 0.0,
        seed: None,
        system: None,
        thinking: None,
        invitation: None,
    };
}
fn generation_body(
    configuration: &LanguageConfiguration,
    prompt: &str,
    output_tokens: u32,
    sampling: Sampling,
) -> serde_json::Value {
    let temperature = if sampling.temperature == 0.0 {
        json!(0)
    } else {
        json!(sampling.temperature)
    };
    let mut options = json!({ "num_predict":output_tokens, "temperature":temperature });
    if let Some(seed) = sampling.seed {
        options["seed"] = json!(seed);
    }
    if let Some(context) = configuration.context_tokens {
        options["num_ctx"] = json!(context);
    }
    let mut messages = Vec::new();
    if let Some(system) = sampling.system {
        messages.push(json!({"role":"system","content":system}));
    }
    messages.push(json!({"role":"user","content":prompt}));
    let mut body = json!({ "model":configuration.model, "stream":false,
        "messages":messages, "options":options });
    if let Some(invitation) = sampling.invitation {
        mark_invitation(&mut body, invitation.kind);
        body["invitation_session"] = json!(invitation.session);
        if invitation.kind.uses_learned_memory() {
            body["learned_attempt"] = json!(invitation.attempt_id);
        }
        if invitation.human_note {
            body["human_note"] = json!(true);
        }
    }
    if let Some(format) = &configuration.response_format {
        body["format"] = json!(format);
    }
    if let Some(thinking) = sampling.thinking {
        body["think"] = json!(thinking);
    }
    body
}
/// Read this optional provider field from its JSON token, never through f64.
/// Its usability is evidence only; it must not decide whether prose is complete.
fn prompt_evaluation_token(raw: &str) -> Option<ProviderPromptEvaluation> {
    use ProviderPromptEvaluationIssue as Issue;
    let raw = raw.trim();
    let reason = if raw == "null" {
        return None;
    } else if raw.starts_with('-') {
        Issue::Negative
    } else if raw.as_bytes().first().is_some_and(u8::is_ascii_digit) {
        if raw.bytes().all(|b| b.is_ascii_digit()) {
            return Some(match raw.parse::<u64>() {
                Ok(count) => ProviderPromptEvaluation::Reported { count },
                Err(_) => ProviderPromptEvaluation::Unusable {
                    reason: Issue::OutOfRange,
                },
            });
        }
        Issue::NonInteger
    } else {
        Issue::WrongType
    };
    Some(ProviderPromptEvaluation::Unusable { reason })
}

struct PromptEvaluationField(Option<ProviderPromptEvaluation>);
impl<'de> Deserialize<'de> for PromptEvaluationField {
    fn deserialize<D: serde::Deserializer<'de>>(
        deserializer: D,
    ) -> std::result::Result<Self, D::Error> {
        struct Visitor;
        impl<'de> serde::de::Visitor<'de> for Visitor {
            type Value = PromptEvaluationField;
            fn expecting(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
                f.write_str("a provider response object")
            }
            fn visit_map<M: serde::de::MapAccess<'de>>(
                self,
                mut map: M,
            ) -> std::result::Result<Self::Value, M::Error> {
                let mut seen = false;
                let mut duplicate = false;
                let mut value = None;
                while let Some(key) = map.next_key::<String>()? {
                    if key == "prompt_eval_count" {
                        let raw = map.next_value::<Box<serde_json::value::RawValue>>()?;
                        duplicate |= seen;
                        seen = true;
                        value = prompt_evaluation_token(raw.get());
                    } else {
                        map.next_value::<serde::de::IgnoredAny>()?;
                    }
                }
                if duplicate {
                    value = Some(ProviderPromptEvaluation::Unusable {
                        reason: ProviderPromptEvaluationIssue::DuplicateField,
                    });
                }
                Ok(PromptEvaluationField(value))
            }
        }
        deserializer.deserialize_map(Visitor)
    }
}

fn decode_generation(bytes: &[u8], model: &str, output_tokens: u32) -> Result<LanguageResponse> {
    #[derive(Deserialize)]
    struct Message {
        content: String,
    }
    #[derive(Deserialize)]
    struct Response {
        done: bool,
        message: Message,
        model: Option<String>,
        done_reason: Option<String>,
        eval_count: Option<i64>,
    }
    let r: Response = serde_json::from_slice(bytes).map_err(|_| {
        error(
            "response-json",
            "The local model returned an invalid nonstreaming response envelope.",
        )
    })?;
    if r.model.as_deref().is_some_and(|returned| returned != model) {
        return Err(error("model-identity", "The provider returned a different model identity from the explicitly configured model."));
    }
    // Separate parsing keeps malformed optional metadata from becoming a new
    // serde field-type/duplicate-key rejection in the established reply envelope.
    let provider_prompt_evaluation = serde_json::from_slice::<PromptEvaluationField>(bytes)
        .map_err(|_| {
            error(
                "response-json",
                "The local model returned an invalid nonstreaming response envelope.",
            )
        })?
        .0;
    Ok(LanguageResponse {
        text: r.message.content,
        provider_model: r.model,
        complete: r.done
            && r.done_reason.as_deref() != Some("length")
            && r.eval_count
                .is_none_or(|n| (0..=i64::from(output_tokens)).contains(&n)),
        stop_reason: r.done_reason,
        token_count: r.eval_count,
        provider_prompt_evaluation,
    })
}
pub fn generate(
    configuration: &LanguageConfiguration,
    prompt: &str,
    cancel: &AtomicBool,
) -> Result<LanguageResponse> {
    generate_with_timeout(configuration, prompt, cancel, GENERATION_TIMEOUT)
}
/// Ensure live model text passes `reservoir_core::codec::encode` (whose frozen Swift Unicode
/// oracle omits `U+2200..U+25FF` Mathematical Operators such as `∅` `U+2205` and supplemental
/// symbols). Common math symbols map to visually faithful qualified text (`∅` -> `Ø`, `∞` ->
/// `infinity`, etc.); if unqualified scalars or multi-scalar clusters remain, only qualified
/// graphemes are retained so a single math glyph or emoji can never block a multi-hour run.
pub fn sanitize_for_retained_codec(text: String) -> String {
    if reservoir_core::codec::encode(&text).is_ok() {
        return text;
    }
    let mut mapped = String::with_capacity(text.len());
    for ch in text.chars() {
        match ch {
            '∅' => mapped.push('Ø'),
            '∞' => mapped.push_str("infinity"),
            '≈' => mapped.push_str("~="),
            '≠' => mapped.push_str("!="),
            '≤' => mapped.push_str("<="),
            '≥' => mapped.push_str(">="),
            '±' => mapped.push_str("+/-"),
            '×' => mapped.push('x'),
            '÷' => mapped.push('/'),
            '∑' => mapped.push_str("sum"),
            '∫' => mapped.push_str("integral"),
            '∂' => mapped.push('d'),
            '∇' => mapped.push_str("grad"),
            '√' => mapped.push_str("sqrt"),
            '∈' => mapped.push_str("in"),
            '∉' => mapped.push_str("not in"),
            '∝' => mapped.push('~'),
            '•' | '∙' | '⋅' => mapped.push_str("·"),
            '─' | '━' | '—' => mapped.push_str("—"),
            _ => {
                let mut buf = [0u8; 4];
                let slice = ch.encode_utf8(&mut buf);
                if reservoir_core::codec::encode(slice).is_ok() {
                    mapped.push(ch);
                }
            }
        }
    }
    if reservoir_core::codec::encode(&mapped).is_ok() {
        return if mapped.trim().is_empty() {
            "...".to_owned()
        } else {
            mapped
        };
    }
    // Fallback if a multi-codepoint combining cluster was still outside `CLUSTERS`
    let ascii_safe: String = mapped
        .chars()
        .filter(|c| {
            c.is_ascii() || matches!(*c, '’' | '‘' | '“' | '”' | '—' | '–' | '…' | '·' | 'Ø')
        })
        .collect();
    if ascii_safe.trim().is_empty() {
        "...".to_owned()
    } else {
        ascii_safe
    }
}

/// Sustained-only explicit budgets. Finite stage/action callers keep generate().
pub fn generate_sustained(
    configuration: &LanguageConfiguration,
    prompt: &str,
    cancel: &AtomicBool,
    output_tokens: u32,
    request_deadline_seconds: u64,
    sampling: Sampling,
) -> Result<LanguageResponse> {
    reservoir_core::sustained::validate_generation_budget(
        output_tokens,
        request_deadline_seconds,
        configuration.context_tokens,
    )
    .map_err(|e| error("configuration", e.to_string()))?;
    let mut resp = generate_with_limits(
        configuration,
        prompt,
        cancel,
        Duration::from_secs(request_deadline_seconds),
        output_tokens,
        sampling,
    )?;
    // Preserve the original body for exact validation at settlement. In
    // particular a malformed reserved response must not become normal prose.
    if !matches!(resp.stop_reason.as_deref(), Some(EMPTY_STOP | QUIET_WINDOW)) {
        resp.text = sanitize_for_retained_codec(resp.text);
    }
    Ok(resp)
}
fn generate_with_timeout(
    configuration: &LanguageConfiguration,
    prompt: &str,
    cancel: &AtomicBool,
    timeout: Duration,
) -> Result<LanguageResponse> {
    generate_with_limits(
        configuration,
        prompt,
        cancel,
        timeout,
        256,
        Sampling::GREEDY,
    )
}
fn generate_with_limits(
    configuration: &LanguageConfiguration,
    prompt: &str,
    cancel: &AtomicBool,
    timeout: Duration,
    output_tokens: u32,
    sampling: Sampling,
) -> Result<LanguageResponse> {
    validate_configuration(configuration)?;
    if prompt.len() > MAXIMUM_BYTES {
        return Err(error(
            "prompt-size",
            "The prepared prompt exceeds the bounded local request size.",
        ));
    }
    let invitation = sampling
        .invitation
        .as_ref()
        .map(|turn| (turn.kind, turn.human_note));
    bounded(cancel, timeout, async {
        let bytes = request(
            configuration,
            Some(generation_body(
                configuration,
                prompt,
                output_tokens,
                sampling,
            )),
            timeout,
        )
        .await?;
        let response = decode_generation(
            &bytes,
            configuration.model.as_deref().unwrap(),
            output_tokens,
        )?;
        if let Some((kind, human_note)) = invitation {
            verify_invitation_mode(&bytes, kind, human_note, prompt, &response)?;
        }
        Ok(response)
    })
}

#[cfg(test)]
#[path = "model_transport_tests.rs"]
mod tests;

/// One embedding of one text from the configured loopback service's `/api/embed`.
#[derive(Clone, Debug, PartialEq, serde::Serialize)]
#[serde(rename_all = "camelCase")]
pub struct EmbeddingReceipt {
    pub vector: Vec<f64>,
    pub model: String,
    pub digest: Option<String>,
}
pub fn embedding_body(model: &str, text: &str) -> serde_json::Value {
    json!({ "model": model, "input": [text], "truncate": false })
}
pub fn decode_embedding(bytes: &[u8], model: &str) -> Result<EmbeddingReceipt> {
    #[derive(serde::Deserialize)]
    struct Body {
        model: Option<String>,
        embeddings: Vec<Vec<f64>>,
    }
    let body: Body = serde_json::from_slice(bytes).map_err(|_| {
        error(
            "embedding",
            "The local service did not return a valid embedding.",
        )
    })?;
    if body.model.as_deref().is_some_and(|m| m != model) {
        return Err(error(
            "embedding",
            "The embedding service answered for a different model.",
        ));
    }
    let [vector] = body.embeddings.as_slice() else {
        return Err(error(
            "embedding",
            "Expected exactly one embedding for one text.",
        ));
    };
    if vector.is_empty() || vector.len() > 8192 || vector.iter().any(|x| !x.is_finite()) {
        return Err(error(
            "embedding",
            "The embedding has an unusable dimension or value.",
        ));
    }
    Ok(EmbeddingReceipt {
        vector: vector.clone(),
        model: model.to_owned(),
        digest: None,
    })
}
/// Embed one entry's text with the loopback service named by `configuration` and the
/// embedding `model`; bounded by the same deadline and size limits as generation.
pub fn embed(
    configuration: &LanguageConfiguration,
    model: &str,
    text: &str,
    cancel: &AtomicBool,
    deadline_seconds: u64,
) -> Result<EmbeddingReceipt> {
    validate_configuration(configuration)?;
    if text.len() > MAXIMUM_BYTES {
        return Err(error(
            "prompt-size",
            "The entry exceeds the bounded embedding request size.",
        ));
    }
    let timeout = Duration::from_secs(deadline_seconds);
    bounded(cancel, timeout, async {
        let bytes = request_path(
            configuration,
            Some(("api/embed", embedding_body(model, text))),
            timeout,
        )
        .await?;
        decode_embedding(&bytes, model)
    })
}

#[derive(Debug)]
pub enum BeneathStatus {
    Offline,
    Unsupported,
    Ready(serde_json::Value),
}

/// An occupied port, a slow response or an invalid status must never prompt a second launch.
pub fn beneath_status(endpoint: &str, cancel: &AtomicBool) -> Result<BeneathStatus> {
    validate_endpoint(endpoint)?;
    let trimmed = endpoint.trim_end_matches('/').to_owned();
    // A closed loopback port on Windows can take longer than 800 ms to
    // report a refusal. Wait for that result. A timeout is still ambiguous
    // and must never be interpreted as permission to start a writer.
    let timeout = if cfg!(windows) {
        Duration::from_secs(4)
    } else {
        Duration::from_millis(800)
    };
    bounded(cancel, timeout, async move {
        let client = reqwest::Client::builder()
            .no_proxy()
            .redirect(reqwest::redirect::Policy::none())
            .retry(reqwest::retry::never())
            .timeout(timeout)
            .connect_timeout(timeout)
            .http1_only()
            .pool_max_idle_per_host(0)
            .resolve_to_addrs(
                "localhost",
                &[
                    SocketAddr::new(IpAddr::V4(Ipv4Addr::LOCALHOST), 0),
                    SocketAddr::new(IpAddr::V6(Ipv6Addr::LOCALHOST), 0),
                ],
            )
            .build()
            .map_err(network)?;
        let mut response = match client
            .get(format!("{trimmed}/beneath/status"))
            .header("Accept", "application/json")
            .send()
            .await
        {
            Ok(response) => response,
            Err(e) if e.is_connect() && !e.is_timeout() => return Ok(BeneathStatus::Offline),
            Err(e) => return Err(network(e)),
        };
        match response.status().as_u16() {
            200 => {}
            404 => return Ok(BeneathStatus::Unsupported),
            status => {
                return Err(error(
                    "http-status",
                    format!("The writer status request returned HTTP {status}."),
                ))
            }
        }
        let too_large = || {
            error(
                "response-size",
                "The Metal writer status exceeded four MiB.",
            )
        };
        if response
            .content_length()
            .is_some_and(|n| n > MAXIMUM_BENEATH_STATUS_BYTES as u64)
        {
            return Err(too_large());
        }
        let mut bytes = Vec::new();
        while let Some(chunk) = response.chunk().await.map_err(network)? {
            if chunk.len() > MAXIMUM_BENEATH_STATUS_BYTES - bytes.len() {
                return Err(too_large());
            }
            bytes.extend_from_slice(&chunk);
        }
        let invalid = || {
            error(
                "writer-status",
                "The service returned an invalid Metal writer status.",
            )
        };
        let status: serde_json::Value = serde_json::from_slice(&bytes).map_err(|_| invalid())?;
        if status["engine"]
            .as_str()
            .is_none_or(|s| s.trim().is_empty())
            || !status["turns"].is_u64()
        {
            return Err(invalid());
        }
        Ok(BeneathStatus::Ready(status))
    })
}

pub fn validate_continuous_writer(configuration: &LanguageConfiguration) -> Result<()> {
    validate_configuration(configuration)?;
    let endpoint = configuration.endpoint.as_deref().unwrap_or_default();
    if !endpoint.trim_end_matches('/').ends_with(":11435") {
        return Err(error(
            "configuration",
            "Continuous writing requires the local Metal writer on port 11435.",
        ));
    }
    Ok(())
}

/// A fresh run must never continue a previous writer's KV cache. Refuse to send
/// a reset to a legacy writer, which would interrupt a generation even if busy.
pub fn reset_continuous_writer(
    configuration: &LanguageConfiguration,
    invitation: Option<ContinuousInvitation>,
) -> Result<()> {
    validate_continuous_writer(configuration)?;
    checked_idle_reset(configuration, invitation)
}

fn checked_idle_reset(
    configuration: &LanguageConfiguration,
    invitation: Option<ContinuousInvitation>,
) -> Result<()> {
    let prime = invitation == Some(ContinuousInvitation::Prime);
    let learned = invitation.is_some_and(ContinuousInvitation::uses_learned_memory);
    let page = invitation == Some(ContinuousInvitation::OpenPage) || learned;
    let endpoint = configuration.endpoint.as_deref().unwrap_or_default();
    let cancel = AtomicBool::new(false);
    let status = beneath_status(endpoint, &cancel)?;
    let capable = matches!(status, BeneathStatus::Ready(ref s)
        if s["model_only_start"] == true
            && s["model_only_flow"].as_u64() == Some(1)
            && (invitation.is_none() || s["one_invitation"].as_u64() == Some(1))
            && (!page || s["open_page"].as_u64() == Some(1))
            && (!learned || (s["engine"] == "chronotope3d" && s["learned_memory"].as_u64() == Some(1)))
            && (!prime || s["prime_mover"].as_u64() == Some(1))
            && matches!(s["engine"].as_str(), Some("chronotope3d" | "torus3d"))
            && s["served_name"].as_str() == configuration.model.as_deref()
            && s.get("writing_turn").is_some_and(serde_json::Value::is_null));
    if !capable {
        return Err(error(
            "writer-status",
            "The selected Metal writer must be idle and support the chosen opening. Refresh its status.",
        ));
    }

    // The worker rechecks identity and idleness at the reset itself. An HTTP
    // success, a queue acknowledgement, or a generic "ok" cannot certify this.
    let mut body = json!({
        "reset_session": true,
        "only_if_idle": true,
        "model_only_start": true,
        "model_only_flow": 1,
        "served_name": configuration.model,
    });
    if let Some(kind) = invitation {
        mark_invitation(&mut body, kind);
    }
    let timeout = Duration::from_secs(4);
    let bytes = bounded(
        &cancel,
        timeout,
        request_path(configuration, Some(("beneath/config", body)), timeout),
    )?;
    #[derive(Deserialize)]
    struct Receipt {
        idle_reset: bool,
        model_only_flow: u8,
        one_invitation: Option<u8>,
        open_page: Option<u8>,
        learned_memory: Option<u8>,
        prime_mover: Option<u8>,
    }
    if !matches!(
        serde_json::from_slice(&bytes),
        Ok(Receipt {
            idle_reset: true,
            model_only_flow: 1,
            one_invitation: claimed,
            open_page,
            learned_memory,
            prime_mover
        }) if (invitation.is_none() || claimed == Some(1))
            && (!page || open_page == Some(1))
            && learned_memory == learned.then_some(1)
            && prime_mover == prime.then_some(1)
    ) {
        return Err(error(
            "writer-reset",
            "The Metal writer did not confirm a fresh session. Refresh before starting again.",
        ));
    }
    Ok(())
}

/// Best-effort session reset on a loopback `ollama_beneath.py` writer when a brand-new run is
/// created in Reservoir Scope (`POST /beneath/config {"reset_session": true}`). Plain Ollama
/// endpoints (`:11434`) return 404 and are silently ignored.
pub fn beneath_reset(endpoint: &str) {
    if validate_endpoint(endpoint).is_err() {
        return;
    }
    let trimmed = endpoint.trim_end_matches('/').to_owned();
    let timeout = Duration::from_millis(750);
    let cancel = AtomicBool::new(false);
    let _ = bounded(&cancel, timeout, async move {
        let Ok(client) = reqwest::Client::builder()
            .no_proxy()
            .redirect(reqwest::redirect::Policy::none())
            .retry(reqwest::retry::never())
            .timeout(timeout)
            .connect_timeout(timeout)
            .http1_only()
            .pool_max_idle_per_host(0)
            .resolve_to_addrs(
                "localhost",
                &[
                    SocketAddr::new(IpAddr::V4(Ipv4Addr::LOCALHOST), 0),
                    SocketAddr::new(IpAddr::V6(Ipv6Addr::LOCALHOST), 0),
                ],
            )
            .build()
        else {
            return Ok(());
        };
        let _ = client
            .post(format!("{trimmed}/beneath/config"))
            .header("Content-Type", "application/json")
            .body(r#"{"reset_session":true}"#)
            .send()
            .await;
        Ok(())
    });
}
