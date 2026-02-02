mod lidar;

use lidar::{LidarState, start_lidar_scan, stop_lidar_scan, save_scan_data};

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
  tauri::Builder::default()
    .manage(LidarState::default())
    .setup(|app| {
      app.handle().plugin(tauri_plugin_dialog::init())?;
      app.handle().plugin(tauri_plugin_fs::init())?;
      if cfg!(debug_assertions) {
        app.handle().plugin(
          tauri_plugin_log::Builder::default()
            .level(log::LevelFilter::Info)
            .build(),
        )?;
      }
      Ok(())
    })
    .invoke_handler(tauri::generate_handler![
      start_lidar_scan,
      stop_lidar_scan,
      save_scan_data
    ])
    .run(tauri::generate_context!())
    .expect("error while running tauri application");
}
