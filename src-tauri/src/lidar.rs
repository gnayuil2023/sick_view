use serde::{Serialize, Deserialize};
use std::io::{Read, Write};
use std::net::TcpStream;
use std::sync::{Arc, Mutex};
use tauri::{AppHandle, Emitter, State};
use tokio::time::{sleep, Duration};

#[derive(Serialize, Deserialize, Clone, Debug)]
pub struct Point {
    pub x: f32,
    pub y: f32,
}

#[derive(Default)]
pub struct LidarState {
    pub is_running: Arc<Mutex<bool>>,
}

#[tauri::command]
pub async fn start_lidar_scan(
    app: AppHandle,
    ip: String,
    port: u16,
    model: String,
    state: State<'_, LidarState>,
) -> Result<(), String> {
    let is_running = state.is_running.clone();
    
    {
        let mut running = is_running.lock().map_err(|e| e.to_string())?;
        if *running {
            return Err("Scan already running".into());
        }
        *running = true;
    }

    tokio::spawn(async move {
        match TcpStream::connect(format!("{}:{}", ip, port)) {
            Ok(mut stream) => {
                let _ = stream.set_read_timeout(Some(std::time::Duration::from_secs(5)));
                
                // SICK CoLa-A initialization commands
                let mut cmds = vec![
                    "sMN SetAccessMode 03 F4724744",
                    "sMN LMCstartmeas",
                    "sMN Run",
                ];

                // Model specific commands
                if model.contains("LMS5") {
                    cmds.push("sEN LMDscandata 1");
                } else if model.contains("LMS1") {
                    cmds.push("sEN LMDscandata 1");
                } else {
                    cmds.push("sEN LMDscandata 1");
                }

                for cmd in cmds {
                    let full_cmd = format!("\x02{}\x03", cmd);
                    if let Err(e) = stream.write_all(full_cmd.as_bytes()) {
                        eprintln!("Failed to send command: {}", e);
                        break;
                    }
                    sleep(Duration::from_millis(100)).await;
                }

                let mut buffer = vec![0u8; 65536];
                let mut data_acc = String::new();

                loop {
                    {
                        let running = is_running.lock().unwrap();
                        if !*running { break; }
                    }

                    match stream.read(&mut buffer) {
                        Ok(n) if n > 0 => {
                            data_acc.push_str(&String::from_utf8_lossy(&buffer[..n]));
                            
                            while let Some(stx_pos) = data_acc.find('\x02') {
                                if let Some(etx_pos) = data_acc[stx_pos..].find('\x03') {
                                    let frame = &data_acc[stx_pos + 1..stx_pos + etx_pos];
                                    let frame_content = frame.to_string();
                                    data_acc = data_acc[stx_pos + etx_pos + 1..].to_string();
                                    
                                    if frame_content.contains("LMDscandata") {
                                        if let Some(points) = parse_sick_frame(&frame_content) {
                                            app.emit("lidar-points", points).unwrap();
                                        }
                                    }
                                } else {
                                    break;
                                }
                            }
                        }
                        Ok(_) => break, // Connection closed
                        Err(_) => {
                            sleep(Duration::from_millis(10)).await;
                            continue;
                        }
                    }
                }
            }
            Err(e) => {
                eprintln!("Connection failed: {}", e);
            }
        }
        
        let mut running = is_running.lock().unwrap();
        *running = false;
        app.emit("lidar-status", "Disconnected").unwrap();
    });

    Ok(())
}

#[tauri::command]
pub fn stop_lidar_scan(state: State<'_, LidarState>) -> Result<(), String> {
    let mut running = state.is_running.lock().map_err(|e| e.to_string())?;
    *running = false;
    Ok(())
}

use std::fs::File;

#[tauri::command]
pub async fn save_scan_data(data: String, path: String) -> Result<(), String> {
    let mut file = File::create(path).map_err(|e| e.to_string())?;
    file.write_all(data.as_bytes()).map_err(|e| e.to_string())?;
    Ok(())
}

fn parse_sick_frame(frame: &str) -> Option<Vec<Point>> {
    let parts: Vec<&str> = frame.split_whitespace().collect();
    let dist_index = parts.iter().position(|&r| r == "DIST1")?;
    
    if parts.len() < dist_index + 6 { return None; }

    // Parse geometry info
    let scale_factor = 1.0; // Simplified for common LMS cases, real one needs IEEE754 parse
    let offset = i32::from_str_radix(parts[dist_index + 2], 16).unwrap_or(0) as f32;
    let start_angle_raw = i32::from_str_radix(parts[dist_index + 3], 16).unwrap_or(0);
    let start_angle = start_angle_raw as f32 / 10000.0;
    let step_width = i32::from_str_radix(parts[dist_index + 4], 16).unwrap_or(0) as f32 / 10000.0;
    let num_points = usize::from_str_radix(parts[dist_index + 5], 16).unwrap_or(0);

    if parts.len() < dist_index + 6 + num_points { return None; }

    let mut points = Vec::with_capacity(num_points);
    for i in 0..num_points {
        let dist_raw = u32::from_str_radix(parts[dist_index + 6 + i], 16).unwrap_or(0);
        let dist = (dist_raw as f32 * scale_factor) + offset;
        
        if dist > 0.0 && dist < 80000.0 {
            let r = dist / 1000.0;
            let angle = start_angle + (i as f32 * step_width);
            let rad = angle.to_radians();
            
            // Standard SICK coordinate transform (0 deg is front, + is CCW)
            // GUI: +Y is front, -X is left
            let x = -r * rad.sin();
            let y = r * rad.cos();
            points.push(Point { x, y });
        }
    }

    Some(points)
}
