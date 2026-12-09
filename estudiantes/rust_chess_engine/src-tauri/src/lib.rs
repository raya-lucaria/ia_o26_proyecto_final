mod engine;

use tauri::webview::PageLoadEvent;
use tauri::{Manager, RunEvent, WindowEvent};

pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .manage(engine::Engines::default())
        .invoke_handler(tauri::generate_handler![engine::engine_start, engine::engine_send, engine::engine_stop])
        // A page (re)load wipes the frontend's state, so any engine still running has no owner left.
        .on_page_load(|webview, payload| {
            if matches!(payload.event(), PageLoadEvent::Started) {
                webview.app_handle().state::<engine::Engines>().kill_all();
            }
        })
        .build(tauri::generate_context!())
        .expect("error while building the application")
        .run(|app, event| match event {
            // Never leave an engine running behind us.
            RunEvent::Exit | RunEvent::WindowEvent { event: WindowEvent::Destroyed, .. } => {
                app.state::<engine::Engines>().kill_all();
            }
            _ => {}
        });
}
