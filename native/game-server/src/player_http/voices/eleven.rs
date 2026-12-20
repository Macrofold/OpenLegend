//! ElevenLabs Text to Dialogue. No redirects, retries or provider error
//! bodies in diagnostics. Alignment is optional and never authorizes a word.
use super::*;
use base64::{Engine, engine::general_purpose::STANDARD};
use futures_util::{SinkExt, StreamExt};
use std::{
    future::{Future, poll_fn},
    task::Poll,
};
use tokio_tungstenite::{
    Connector, connect_async_tls_with_config,
    tungstenite::{Message, client::IntoClientRequest, protocol::WebSocketConfig},
};

/// Load the operating system's trust store at voice host setup. The default
/// WebSocket connector does this synchronous work again on every connection.
/// Only TLS configuration is shared. Each purchase still opens its own socket.
pub(super) fn tls() -> Option<Arc<rustls::ClientConfig>> {
    let mut roots = rustls::RootCertStore::empty();
    roots.add_parsable_certificates(rustls_native_certs::load_native_certs().certs);
    if roots.is_empty() {
        return None;
    }
    Some(Arc::new(
        rustls::ClientConfig::builder()
            .with_root_certificates(roots)
            .with_no_client_auth(),
    ))
}

#[derive(Deserialize)]
struct Packet<'a> {
    #[serde(borrow)]
    audio: Option<&'a str>,
    #[serde(default)]
    is_final: bool,
    error: Option<serde::de::IgnoredAny>,
    message: Option<serde::de::IgnoredAny>,
}

async fn guarded<T, E>(
    state: &PlayerRoutes,
    take: &Take,
    deadline: Instant,
    op: impl Future<Output = Result<T, E>>,
) -> Option<T> {
    let mut op = std::pin::pin!(op);
    if Instant::now() >= deadline {
        return None;
    }
    tokio::time::timeout_at(
        deadline,
        poll_fn(|cx| {
            take.permitted(state, || op.as_mut().poll(cx).map(Result::ok))
                .unwrap_or(Poll::Ready(None))
        }),
    )
    .await
    .ok()?
}

pub(super) async fn synthesize(
    state: &PlayerRoutes,
    plan: &Plan,
    take: &Take,
    due: Instant,
    receipt: &mut VoiceReceipt,
) -> bool {
    let result = stream(state, plan, take, due, receipt).await.is_some();
    if result {
        receipt.outcome = "complete"
    }
    result
}

async fn stream(
    state: &PlayerRoutes,
    plan: &Plan,
    take: &Take,
    due: Instant,
    receipt: &mut VoiceReceipt,
) -> Option<()> {
    let host = &state.saves.voices;
    let config = host.config.get()?;
    let url = format!(
        "wss://api.elevenlabs.io/v1/text-to-dialogue/stream-input?model_id={}&output_format=pcm_24000&sync_alignment=true&seed={}",
        plan.purchase.model, plan.seed
    );
    let mut request = url.into_client_request().ok()?;
    request
        .headers_mut()
        .insert("xi-api-key", config.key.clone());
    let options = WebSocketConfig::default()
        .max_frame_size(Some(4 << 20))
        .max_message_size(Some(4 << 20));
    let mut deadline = due + PROGRESS;
    receipt.outcome = "connection";
    // Handshake carries service credentials only. Negotiating TLS must
    // never occupy the game disclosure lock.
    take.permitted(state, || ())?;
    let (mut socket, reply) = tokio::time::timeout_at(
        deadline,
        connect_async_tls_with_config(
            request,
            Some(options),
            true,
            Some(Connector::Rustls(config.tls.clone())),
        ),
    )
    .await
    .ok()?
    .ok()?;
    let request_id = reply
        .headers()
        .get("request-id")
        .and_then(|v| v.to_str().ok())
        .filter(|id| crate::store::voices::valid_provider_id(id))
        .map(str::to_owned);
    receipt.outcome = "send";
    guarded(
        state,
        take,
        deadline,
        socket.send(Message::text(plan.registration.clone())),
    )
    .await?;
    // Until the first poll of the text frame no synthesis can be billed.
    // Beyond that boundary, cancellation or a write failure is ambiguous.
    let text = Message::text(plan.input.clone());
    guarded(state, take, deadline, async {
        receipt.dispatched = true;
        receipt.provider_id = request_id;
        socket.send(text).await
    })
    .await?;
    guarded(
        state,
        take,
        deadline,
        socket.send(Message::text(r#"{"close_socket":true}"#)),
    )
    .await?;
    let mut received = false;
    loop {
        receipt.outcome = "stream";
        let message = tokio::time::timeout_at(deadline, socket.next())
            .await
            .ok()??
            .ok()?;
        take.permitted(state, || ())?;
        let data = match message {
            Message::Text(text) => text,
            Message::Ping(_) | Message::Pong(_) => continue,
            _ => return None,
        };
        receipt.outcome = "malformed";
        let packet: Packet = serde_json::from_str(&data).ok()?;
        if packet.error.is_some() || packet.message.is_some() {
            receipt.outcome = "refused";
            return None;
        }
        if let Some(audio) = packet.audio.filter(|s| !s.is_empty()) {
            let block = STANDARD.decode(audio).ok()?;
            take.append(host, block)?;
            received = true;
            deadline = (Instant::now() + PROGRESS).min(due + RETENTION);
        }
        if packet.is_final {
            return received.then_some(());
        }
    }
}
