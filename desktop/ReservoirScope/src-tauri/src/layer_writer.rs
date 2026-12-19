//! Owned subprocess client for `reservoir-layer-writer/1` (PLAN-0.58.0.md B3/B4).
//! Speaks newline-delimited JSON over stdin/stdout with no listening socket, bounded line
//! lengths, out-of-band `cancel`, and fail-closed `Drop` termination.
#![allow(dead_code)]

use crate::files::AppError;
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::{
    io::{BufRead, BufReader, Write},
    path::Path,
    process::{Child, ChildStdin, Command, Stdio},
    sync::{
        atomic::{AtomicBool, AtomicU64, Ordering},
        mpsc::{self, Receiver},
    },
    thread::{self, JoinHandle},
    time::{Duration, Instant},
};

pub const PROTOCOL_VERSION: &str = "reservoir-layer-writer/1";
const MAX_RESPONSE_LINE_BYTES: usize = 8 * 1024 * 1024;

fn err(category: &str, message: impl Into<String>) -> AppError {
    AppError::new("layer-writer", category, message)
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct LayerWriterMessage {
    pub role: String,
    pub content: String,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct LayerPushSpec {
    pub layer: u32,
    pub vector: Vec<f64>,
    pub scale: f64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct LayerWriteRequest {
    pub messages: Vec<LayerWriterMessage>,
    pub max_tokens: u32,
    pub seed: u64,
    pub temperature: f64,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub push: Option<LayerPushSpec>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct LayerWriteReceipt {
    pub push_applied: bool,
    pub push_layer: u32,
    pub read_layer: u32,
    pub push_l2: f64,
    pub push_scale: f64,
    pub centres_sha256: String,
    pub d25_sha256: String,
    pub elapsed_seconds: f64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct LayerWriteResult {
    pub text: String,
    pub kept_text: String,
    pub tokens: u32,
    pub prompt_tokens: u32,
    pub ended: bool,
    pub stop_reason: String,
    pub d25: Vec<f64>,
    pub d34: Vec<f64>,
    pub trace: Vec<Vec<f64>>,
    pub signals: Value,
    pub receipt: LayerWriteReceipt,
}

pub struct LayerWriterProcess {
    child: Child,
    stdin: Option<ChildStdin>,
    responses: Receiver<std::result::Result<String, String>>,
    reader: Option<JoinHandle<()>>,
    next_id: AtomicU64,
}

impl LayerWriterProcess {
    pub fn spawn(python_path: &Path, worker_entry: &Path) -> Result<Self, AppError> {
        if !python_path.is_absolute() || !worker_entry.is_absolute() {
            return Err(err(
                "configuration",
                "Layer writer requires absolute python and entrypoint paths",
            ));
        }
        let mut child = Command::new(python_path)
            .arg("-u")
            .arg(worker_entry)
            .env("HF_HUB_OFFLINE", "1")
            .env("PYTHONUNBUFFERED", "1")
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::null())
            .spawn()
            .map_err(|e| err("spawn", format!("Could not start layer writer: {e}")))?;
        let stdin = child
            .stdin
            .take()
            .ok_or_else(|| err("spawn", "Layer writer stdin unavailable"))?;
        let stdout = child
            .stdout
            .take()
            .ok_or_else(|| err("spawn", "Layer writer stdout unavailable"))?;
        let (tx, rx) = mpsc::channel();
        let reader = thread::spawn(move || {
            let mut buf = BufReader::new(stdout);
            loop {
                let mut line = Vec::new();
                match buf.read_until(b'\n', &mut line) {
                    Ok(0) => break,
                    Ok(n) if n > MAX_RESPONSE_LINE_BYTES => {
                        let _ = tx.send(Err("Layer writer response exceeded 8 MiB".into()));
                        break;
                    }
                    Ok(_) => match String::from_utf8(line) {
                        Ok(text) if !text.trim().is_empty() => {
                            if tx.send(Ok(text)).is_err() {
                                break;
                            }
                        }
                        Ok(_) => {}
                        Err(e) => {
                            let _ = tx.send(Err(format!("Invalid UTF-8 from layer writer: {e}")));
                            break;
                        }
                    },
                    Err(e) => {
                        let _ = tx.send(Err(format!("Layer writer stdout read error: {e}")));
                        break;
                    }
                }
            }
        });
        Ok(Self {
            child,
            stdin: Some(stdin),
            responses: rx,
            reader: Some(reader),
            next_id: AtomicU64::new(1),
        })
    }

    fn send_raw(&mut self, value: &Value) -> Result<(), AppError> {
        let mut encoded = serde_json::to_vec(value).map_err(|e| err("encode", e.to_string()))?;
        encoded.push(b'\n');
        let stdin = self
            .stdin
            .as_mut()
            .ok_or_else(|| err("closed", "Layer writer stdin is closed"))?;
        stdin
            .write_all(&encoded)
            .and_then(|_| stdin.flush())
            .map_err(|e| err("io", format!("Could not send request to layer writer: {e}")))
    }

    pub fn request(
        &mut self,
        command: &str,
        mut fields: Value,
        timeout: Duration,
        cancel: &AtomicBool,
    ) -> Result<Value, AppError> {
        let req_id = format!("lw-{}", self.next_id.fetch_add(1, Ordering::Relaxed));
        let obj = fields
            .as_object_mut()
            .ok_or_else(|| err("encode", "Request payload must be a JSON object"))?;
        obj.insert("id".into(), json!(req_id));
        obj.insert("command".into(), json!(command));
        self.send_raw(&fields)?;

        let deadline = Instant::now() + timeout;
        let mut cancel_sent = false;
        loop {
            if cancel.load(Ordering::Acquire) && !cancel_sent {
                let cancel_id = format!("lw-{}", self.next_id.fetch_add(1, Ordering::Relaxed));
                let _ = self.send_raw(&json!({
                    "id": cancel_id,
                    "command": "cancel",
                    "targetId": req_id,
                }));
                cancel_sent = true;
            }
            let now = Instant::now();
            if now >= deadline {
                return Err(err("timeout", "Layer writer request exceeded deadline"));
            }
            let wait = (deadline - now).min(Duration::from_millis(25));
            let line = match self.responses.recv_timeout(wait) {
                Ok(Ok(text)) => text,
                Ok(Err(msg)) => return Err(err("protocol", msg)),
                Err(mpsc::RecvTimeoutError::Timeout) => continue,
                Err(mpsc::RecvTimeoutError::Disconnected) => {
                    return Err(err("disconnected", "Layer writer exited unexpectedly"));
                }
            };
            let parsed: Value = serde_json::from_str(&line)
                .map_err(|e| err("protocol", format!("Invalid JSON from layer writer: {e}")))?;
            if parsed.get("protocolVersion").and_then(Value::as_str) != Some(PROTOCOL_VERSION) {
                return Err(err("protocol", "Unsupported layer writer protocolVersion"));
            }
            let got_id = parsed.get("id").and_then(Value::as_str).unwrap_or_default();
            if got_id != req_id {
                // Out-of-band reply (e.g. from our cancel request); keep waiting for req_id.
                continue;
            }
            match parsed.get("type").and_then(Value::as_str) {
                Some("result") => {
                    if cancel.load(Ordering::Acquire) {
                        return Err(err("cancelled", "Layer writer request was cancelled"));
                    }
                    return Ok(parsed.get("result").cloned().unwrap_or(Value::Null));
                }
                Some("error") => {
                    let code = parsed["error"]["code"].as_str().unwrap_or("worker_error");
                    let msg = parsed["error"]["message"]
                        .as_str()
                        .unwrap_or("Layer writer reported an error");
                    return Err(err(code, msg));
                }
                _ => return Err(err("protocol", "Layer writer response lacked valid type")),
            }
        }
    }

    pub fn initialize(
        &mut self,
        model_path: &str,
        centres_path: &str,
        ground_path: Option<&str>,
        push_layer: u32,
        read_layer: u32,
        timeout: Duration,
        cancel: &AtomicBool,
    ) -> Result<Value, AppError> {
        let mut payload = json!({
            "modelPath": model_path,
            "centresPath": centres_path,
            "pushLayer": push_layer,
            "readLayer": read_layer,
        });
        if let Some(gp) = ground_path {
            payload["groundPath"] = json!(gp);
        }
        self.request("initialize", payload, timeout, cancel)
    }

    pub fn write(
        &mut self,
        req: &LayerWriteRequest,
        timeout: Duration,
        cancel: &AtomicBool,
    ) -> Result<LayerWriteResult, AppError> {
        let payload = serde_json::to_value(req).map_err(|e| err("encode", e.to_string()))?;
        let raw = self.request("write", payload, timeout, cancel)?;
        serde_json::from_value(raw).map_err(|e| err("protocol", format!("Invalid write receipt: {e}")))
    }

    pub fn shutdown(&mut self) -> Result<(), AppError> {
        let cancel = AtomicBool::new(false);
        let res = self.request("shutdown", json!({}), Duration::from_secs(3), &cancel);
        self.stdin.take();
        let _ = self.child.wait();
        res.map(|_| ())
    }
}

impl Drop for LayerWriterProcess {
    fn drop(&mut self) {
        self.stdin.take();
        let _ = self.child.kill();
        let _ = self.child.wait();
        if let Some(handle) = self.reader.take() {
            let _ = handle.join();
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::fs;

    #[test]
    fn layer_writer_process_roundtrips_initialize_pushed_write_and_shutdown() {
        let dir = tempfile::tempdir().unwrap();
        let stub = dir.path().join("stub_worker.py");
        fs::write(
            &stub,
            r#"import json, sys
for line in sys.stdin:
    req = json.loads(line)
    cmd = req["command"]
    if cmd == "initialize":
        res = {"modelPath": req["modelPath"], "hiddenWidth": 4, "nu25": 264.549}
    elif cmd == "write":
        pushed = req.get("push") is not None
        res = {
            "text": "A quiet reflection.",
            "keptText": "A quiet reflection.",
            "tokens": 4,
            "promptTokens": 12,
            "ended": True,
            "stopReason": "stop",
            "d25": [1.0, 0.0, 0.0, 0.0] if pushed else [0.0, 1.0, 0.0, 0.0],
            "d34": [0.0, 0.0, 1.0, 0.0],
            "trace": [[0.0] * 18],
            "signals": {"hesitation_mean": 1.0},
            "receipt": {
                "pushApplied": pushed,
                "pushLayer": 25,
                "readLayer": 34,
                "pushL2": 1.5 if pushed else 0.0,
                "pushScale": 1.0 if pushed else 0.0,
                "centresSha256": "a" * 64,
                "d25Sha256": "b" * 64,
                "elapsedSeconds": 0.01,
            },
        }
    elif cmd == "shutdown":
        print(json.dumps({"id": req["id"], "command": cmd, "type": "result", "protocolVersion": "reservoir-layer-writer/1", "result": {"shutdown": True}}), flush=True)
        break
    else:
        res = {}
    print(json.dumps({"id": req["id"], "command": cmd, "type": "result", "protocolVersion": "reservoir-layer-writer/1", "result": res}), flush=True)
"#,
        )
        .unwrap();

        let python = Path::new("/usr/bin/python3");
        if !python.exists() {
            return;
        }
        let cancel = AtomicBool::new(false);
        let mut proc = LayerWriterProcess::spawn(python, &stub).unwrap();
        let init = proc
            .initialize("/fake/model", "/fake/centres.npz", None, 25, 34, Duration::from_secs(5), &cancel)
            .unwrap();
        assert_eq!(init["hiddenWidth"], json!(4));

        let out = proc
            .write(
                &LayerWriteRequest {
                    messages: vec![LayerWriterMessage {
                        role: "user".into(),
                        content: "There is no work to do right now.".into(),
                    }],
                    max_tokens: 64,
                    seed: 20260909,
                    temperature: 0.7,
                    push: Some(LayerPushSpec {
                        layer: 25,
                        vector: vec![1.5, 0.0, 0.0, 0.0],
                        scale: 1.0,
                    }),
                },
                Duration::from_secs(5),
                &cancel,
            )
            .unwrap();
        assert!(out.receipt.push_applied);
        assert_eq!(out.d25, vec![1.0, 0.0, 0.0, 0.0]);
        assert_eq!(out.trace[0].len(), 18);
        proc.shutdown().unwrap();
    }
}
