//! Runs UCI engines as child processes. The frontend sends lines to an engine's stdin and receives
//! its stdout/stderr lines (and its exit) as events. No UCI parsing happens here.

use std::collections::HashMap;
use std::io::{BufRead, BufReader, Read, Write};
use std::process::{Child, ChildStdin, Command, Stdio};
use std::sync::{Arc, Mutex};
use std::thread;

use serde::Serialize;
use tauri::State;
use tauri::ipc::Channel;

#[derive(Clone, Debug, PartialEq, Serialize)]
#[serde(tag = "kind", rename_all = "camelCase")]
pub enum EngineEvent {
    Line { text: String },
    Stderr { text: String },
    /// The process is gone. `code` is None when it was killed by a signal.
    Exit { code: Option<i32> },
}

struct Engine {
    child: Child,
    /// Behind its own lock so a write never holds the shared map lock: if this engine stops reading its
    /// input and the write blocks, the other engines (and stopping this one) still work.
    stdin: Arc<Mutex<ChildStdin>>,
}

/// Running engines by id (the frontend uses one id per engine, so two can run at once).
#[derive(Default)]
pub struct Engines(Arc<Mutex<HashMap<String, Engine>>>);

/// Call `f` for each line of `reader` (lossy UTF-8, line ending removed) until it closes.
fn for_each_line(reader: impl Read, mut f: impl FnMut(String)) {
    for chunk in BufReader::new(reader).split(b'\n') {
        let Ok(bytes) = chunk else { break };
        f(String::from_utf8_lossy(&bytes).trim_end_matches('\r').to_string());
    }
}

fn kill(mut engine: Engine) {
    drop(engine.stdin); // EOF on stdin makes a well-behaved engine quit by itself
    let _ = engine.child.kill(); // also ends a write that is stuck on this engine (it fails with a broken pipe)
    let _ = engine.child.wait();
}

impl Engines {
    /// Start the executable at `path` (no arguments, no shell) and stream its output to `emit`.
    /// An engine already running under `id` is killed first.
    pub fn start(&self, id: &str, path: &str, emit: impl Fn(EngineEvent) + Send + Sync + 'static) -> Result<(), String> {
        let exe = std::fs::canonicalize(path).map_err(|e| format!("cannot open {path}: {e}"))?;
        let meta = std::fs::metadata(&exe).map_err(|e| format!("cannot read {path}: {e}"))?;
        if !meta.is_file() {
            return Err(format!("{path} is not a file"));
        }
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            if meta.permissions().mode() & 0o111 == 0 {
                return Err(format!("{path} is not executable (try chmod +x)"));
            }
        }
        self.stop(id);

        let mut command = Command::new(&exe);
        command.stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped());
        if let Some(dir) = exe.parent() {
            command.current_dir(dir); // engines often look for data files next to themselves
        }
        #[cfg(windows)]
        {
            use std::os::windows::process::CommandExt;
            command.creation_flags(0x0800_0000); // CREATE_NO_WINDOW
        }
        let mut child = command.spawn().map_err(|e| format!("cannot start {path}: {e}"))?;
        let stdin = child.stdin.take().expect("stdin was piped");
        let stdout = child.stdout.take().expect("stdout was piped");
        let stderr = child.stderr.take().expect("stderr was piped");
        let pid = child.id();
        self.0.lock().unwrap().insert(id.to_string(), Engine { child, stdin: Arc::new(Mutex::new(stdin)) });

        let emit = Arc::new(emit);
        let emit_stderr = emit.clone();
        thread::spawn(move || for_each_line(stderr, |text| emit_stderr(EngineEvent::Stderr { text })));

        let (engines, id) = (self.0.clone(), id.to_string());
        thread::spawn(move || {
            for_each_line(stdout, |text| emit(EngineEvent::Line { text }));
            // stdout closed: the engine exited or was killed. Reap it here unless stop() already did.
            let mine = {
                let mut map = engines.lock().unwrap();
                if map.get(&id).is_some_and(|e| e.child.id() == pid) { map.remove(&id) } else { None }
            };
            let code = mine.and_then(|mut e| e.child.wait().ok()).and_then(|status| status.code());
            emit(EngineEvent::Exit { code });
        });
        Ok(())
    }

    /// Write one line to the engine's stdin. The shared map is locked only to find the engine, never during
    /// the write, which can block for as long as the engine does not read.
    pub fn send(&self, id: &str, line: &str) -> Result<(), String> {
        let stdin = {
            let map = self.0.lock().unwrap();
            let engine = map.get(id).ok_or_else(|| format!("engine '{id}' is not running"))?;
            engine.stdin.clone()
        }; // map lock released here
        let mut stdin = stdin.lock().unwrap();
        writeln!(stdin, "{line}")
            .and_then(|_| stdin.flush())
            .map_err(|e| format!("cannot write to engine '{id}': {e}"))
    }

    pub fn stop(&self, id: &str) {
        let engine = self.0.lock().unwrap().remove(id);
        if let Some(engine) = engine {
            kill(engine);
        }
    }

    /// Kill every engine. Called when a window closes and when the app exits.
    pub fn kill_all(&self) {
        let all: Vec<Engine> = self.0.lock().unwrap().drain().map(|(_, e)| e).collect();
        all.into_iter().for_each(kill);
    }
}

#[tauri::command(async)]
pub fn engine_start(id: String, path: String, on_event: Channel<EngineEvent>, engines: State<Engines>) -> Result<(), String> {
    engines.start(&id, &path, move |event| {
        let _ = on_event.send(event); // the frontend may be gone; nothing to do then
    })
}

#[tauri::command(async)]
pub fn engine_send(id: String, line: String, engines: State<Engines>) -> Result<(), String> {
    engines.send(&id, &line)
}

#[tauri::command(async)]
pub fn engine_stop(id: String, engines: State<Engines>) {
    engines.stop(&id);
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::mpsc::{self, Receiver};
    use std::time::Duration;

    fn mock() -> String {
        format!("{}/../mock-engine/mock-engine.ts", env!("CARGO_MANIFEST_DIR"))
    }

    fn start(engines: &Engines, id: &str) -> Receiver<EngineEvent> {
        let (tx, rx) = mpsc::channel();
        let tx = Mutex::new(tx);
        engines.start(id, &mock(), move |e| { let _ = tx.lock().unwrap().send(e); }).unwrap();
        rx
    }

    /// Collect events until one matches `done`; fail after 10 s.
    fn until(rx: &Receiver<EngineEvent>, done: impl Fn(&EngineEvent) -> bool) -> Vec<EngineEvent> {
        let mut seen = vec![];
        loop {
            let event = rx.recv_timeout(Duration::from_secs(10)).expect("timed out waiting for the engine");
            let stop = done(&event);
            seen.push(event);
            if stop { return seen; }
        }
    }

    fn line(text: &str) -> impl Fn(&EngineEvent) -> bool + '_ {
        move |e| matches!(e, EngineEvent::Line { text: t } if t == text)
    }

    #[test]
    fn talks_uci_and_reports_exit_code() {
        let engines = Engines::default();
        let rx = start(&engines, "a");
        engines.send("a", "uci").unwrap();
        let seen = until(&rx, line("uciok"));
        assert!(seen.contains(&EngineEvent::Line { text: "id name MockEngine".into() }));
        engines.send("a", "isready").unwrap();
        until(&rx, line("readyok"));
        engines.send("a", "quit").unwrap();
        until(&rx, |e| matches!(e, EngineEvent::Exit { code: Some(0) }));
    }

    #[test]
    fn reports_a_crash() {
        let engines = Engines::default();
        let rx = start(&engines, "a");
        engines.send("a", "setoption name Misbehave value crash").unwrap();
        engines.send("a", "position startpos").unwrap();
        engines.send("a", "go movetime 10").unwrap();
        until(&rx, |e| matches!(e, EngineEvent::Exit { code: Some(1) }));
        assert!(engines.send("a", "isready").is_err(), "a dead engine is forgotten");
    }

    #[test]
    fn runs_two_engines_at_once_and_stop_kills_one() {
        let engines = Engines::default();
        let (rx_a, rx_b) = (start(&engines, "a"), start(&engines, "b"));
        engines.send("a", "isready").unwrap();
        engines.send("b", "isready").unwrap();
        until(&rx_a, line("readyok"));
        until(&rx_b, line("readyok"));
        engines.stop("a");
        until(&rx_a, |e| matches!(e, EngineEvent::Exit { .. }));
        engines.send("b", "isready").unwrap(); // b is unaffected
        until(&rx_b, line("readyok"));
        engines.kill_all();
        until(&rx_b, |e| matches!(e, EngineEvent::Exit { .. }));
        assert!(engines.send("b", "isready").is_err());
    }

    #[test]
    fn restarting_an_id_replaces_the_old_engine() {
        let engines = Engines::default();
        let old = start(&engines, "a");
        let new = start(&engines, "a");
        until(&old, |e| matches!(e, EngineEvent::Exit { .. }));
        engines.send("a", "isready").unwrap(); // the new engine must not be removed by the old one's cleanup
        until(&new, line("readyok"));
        engines.kill_all();
    }

    /// An engine that never reads its input makes a large write block. That must not freeze the other
    /// engines, and stopping the stuck engine must end the blocked write.
    #[cfg(unix)]
    #[test]
    fn a_stuck_engine_does_not_block_the_others() {
        use std::os::unix::fs::PermissionsExt;
        let script = std::env::temp_dir().join(format!("stuck-engine-{}.sh", std::process::id()));
        std::fs::write(&script, "#!/bin/sh\nexec sleep 60\n").unwrap();
        std::fs::set_permissions(&script, std::fs::Permissions::from_mode(0o755)).unwrap();

        let engines = Arc::new(Engines::default());
        engines.start("stuck", script.to_str().unwrap(), |_| {}).unwrap();
        let writer = {
            let engines = engines.clone();
            thread::spawn(move || engines.send("stuck", &"x".repeat(1 << 20))) // far more than a pipe holds
        };
        thread::sleep(Duration::from_millis(200)); // let the write fill the pipe and block

        let rx = start(&engines, "b"); // start() locks the map: it would wait forever on the old code
        engines.send("b", "isready").unwrap();
        until(&rx, line("readyok"));

        engines.stop("stuck");
        assert!(writer.join().unwrap().is_err(), "the blocked write fails once the engine is gone");
        engines.kill_all();
        let _ = std::fs::remove_file(&script);
    }

    #[test]
    fn rejects_bad_paths() {
        let engines = Engines::default();
        assert!(engines.start("a", "/no/such/engine", |_| {}).unwrap_err().contains("cannot open"));
        assert!(engines.start("a", env!("CARGO_MANIFEST_DIR"), |_| {}).unwrap_err().contains("not a file"));
        let not_exec = format!("{}/Cargo.toml", env!("CARGO_MANIFEST_DIR"));
        assert!(engines.start("a", &not_exec, |_| {}).unwrap_err().contains("not executable"));
    }
}
