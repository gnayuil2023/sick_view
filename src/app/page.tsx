"use client";

import { useState, useEffect, useCallback } from "react";
import { invoke } from "@tauri-apps/api/core";
import { listen } from "@tauri-apps/api/event";
import { PointCloudView } from "@/components/PointCloudView";
import { Play, Square, RefreshCcw, Save, FileVideo, Download, ChevronDown } from "lucide-react";
import { open, save } from "@tauri-apps/plugin-dialog";
import { readFile } from "@tauri-apps/plugin-fs";

interface Point {
  x: number;
  y: number;
}

export default function Home() {
  const [ip, setIp] = useState("192.168.1.10");
  const [port, setPort] = useState(2111);
  const [lidarType, setLidarType] = useState("LMS511-20100");
  const [points, setPoints] = useState<Point[]>([]);
  const [isConnected, setIsConnected] = useState(false);
  const [zoom, setZoom] = useState(1);
  const [history, setHistory] = useState<string[]>([]);
  const [recordedFrames, setRecordedFrames] = useState<{timestamp: string, points: Point[]}[]>([]);
  const [isRecording, setIsRecording] = useState(false);
  const [isPlaying, setIsPlaying] = useState(false);
  const [selectedPoint, setSelectedPoint] = useState<Point | null>(null);

  useEffect(() => {
    // Check if running in Tauri environment
    const isTauri = typeof window !== "undefined" && (window as any).__TAURI_INTERNALS__;

    if (!isTauri) {
      console.log("Running in Web mode - Tauri APIs are disabled");
      return;
    }

    const unlisten = listen<Point[]>("lidar-points", (event) => {
      setPoints(event.payload);
      if (isRecording) {
        setRecordedFrames(prev => [...prev, {
          timestamp: new Date().toISOString(),
          points: event.payload
        }]);
      }
    });

    const unlistenStatus = listen<string>("lidar-status", (event) => {
      if (event.payload === "Disconnected") {
        setIsConnected(false);
      }
    });

    return () => {
      if (isTauri) {
        unlisten.then((f) => f());
        unlistenStatus.then((f) => f());
      }
    };
  }, []);

  const handleConnect = async () => {
    if (!(typeof window !== "undefined" && (window as any).__TAURI_INTERNALS__)) {
      alert("Connect function is only available in Desktop version.");
      return;
    }
    try {
      await invoke("start_lidar_scan", { ip, port: Number(port), model: lidarType });
      setIsConnected(true);
      setHistory(prev => [...prev, `[${new Date().toLocaleTimeString()}] Connected to ${ip} (${lidarType})`]);
    } catch (error) {
      console.error(error);
      alert(`Connection failed: ${error}`);
    }
  };

  const handleDisconnect = async () => {
    try {
      await invoke("stop_lidar_scan");
      setIsConnected(false);
      setHistory(prev => [...prev, `[${new Date().toLocaleTimeString()}] Disconnected`]);
    } catch (error) {
      console.error(error);
    }
  };

  const handleToggleRecord = async () => {
    const isTauri = typeof window !== "undefined" && (window as any).__TAURI_INTERNALS__;
    if (!isTauri) {
      alert("Recording is only available in Desktop version.");
      return;
    }

    if (!isRecording) {
      setRecordedFrames([]);
      setIsRecording(true);
      setHistory(prev => [...prev, `[${new Date().toLocaleTimeString()}] Recording started`]);
    } else {
      setIsRecording(false);
      setHistory(prev => [...prev, `[${new Date().toLocaleTimeString()}] Recording stopped (${recordedFrames.length} frames)`]);
      
      const filePath = await save({
        filters: [{ name: 'JSON', extensions: ['json'] }],
        defaultPath: `scan_${new Date().getTime()}.json`
      });

      if (filePath) {
        try {
          await invoke("save_scan_data", { 
            data: JSON.stringify({ frames: recordedFrames }), 
            path: filePath 
          });
          alert("Recording saved successfully!");
        } catch (e) {
          alert(`Failed to save: ${e}`);
        }
      }
    }
  };

  const handlePlayFile = async () => {
    const isTauri = typeof window !== "undefined" && (window as any).__TAURI_INTERNALS__;
    if (!isTauri) {
      alert("File playback is only available in Desktop version.");
      return;
    }

    const selected = await open({
      multiple: false,
      filters: [{ name: 'JSON', extensions: ['json'] }]
    });

    if (selected && !Array.isArray(selected)) {
      try {
        const contents = await readFile(selected);
        const data = JSON.parse(new TextDecoder().decode(contents));
        const frames = data.frames || [];
        
        if (frames.length === 0) {
          alert("No frames found in file");
          return;
        }

        setIsPlaying(true);
        setHistory(prev => [...prev, `[${new Date().toLocaleTimeString()}] Playing ${frames.length} frames...`]);
        
        // Disconnect if connected
        if (isConnected) await handleDisconnect();

        let currentFrame = 0;
        const interval = setInterval(() => {
          if (currentFrame >= frames.length) {
            clearInterval(interval);
            setIsPlaying(false);
            setHistory(prev => [...prev, `[${new Date().toLocaleTimeString()}] Playback finished`]);
            return;
          }
          setPoints(frames[currentFrame].points);
          currentFrame++;
        }, 66); // ~15 FPS
      } catch (e) {
        alert(`Failed to read file: ${e}`);
      }
    }
  };

  return (
    <main className="flex min-h-screen flex-col items-center bg-[#121212] text-white p-4">
      {/* Header / Toolbar */}
      <div className="w-full max-w-5xl flex items-center gap-4 bg-[#222] p-4 rounded-xl mb-6 shadow-2xl border border-gray-800">
        <div className="flex items-center gap-2">
          <span className="text-sm font-bold text-gray-400 uppercase tracking-wider">IP:</span>
          <input
            value={ip}
            onChange={(e) => setIp(e.target.value)}
            className="bg-[#111] border border-gray-700 rounded px-2 py-1 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 w-36"
          />
        </div>
        <div className="flex items-center gap-2">
          <span className="text-sm font-bold text-gray-400 uppercase tracking-wider">Port:</span>
          <input
            type="number"
            value={port}
            onChange={(e) => setPort(Number(e.target.value))}
            className="bg-[#111] border border-gray-700 rounded px-2 py-1 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 w-20"
          />
        </div>

        <div className="flex items-center gap-2">
          <span className="text-sm font-bold text-gray-400 uppercase tracking-wider">Model:</span>
          <select
            value={lidarType}
            onChange={(e) => setLidarType(e.target.value)}
            className="bg-[#111] border border-gray-700 rounded px-2 py-1 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 appearance-none cursor-pointer"
          >
            <option value="LMS511-20100">LMS511-20100</option>
            <option value="LMS141-15100">LMS141-15100</option>
            <option value="LMS5XX">LMS5XX</option>
            <option value="LMS1XX">LMS1XX</option>
          </select>
        </div>
        
        <div className="h-6 w-px bg-gray-700 mx-2" />

        {!isConnected ? (
          <button
            onClick={handleConnect}
            className="flex items-center gap-2 bg-green-600 hover:bg-green-700 text-white px-4 py-1.5 rounded-lg text-sm font-bold transition-all active:scale-95"
          >
            <Play size={16} /> Connect
          </button>
        ) : (
          <button
            onClick={handleDisconnect}
            className="flex items-center gap-2 bg-red-600 hover:bg-red-700 text-white px-4 py-1.5 rounded-lg text-sm font-bold transition-all active:scale-95"
          >
            <Square size={16} /> Stop
          </button>
        )}

        <button 
          onClick={handleToggleRecord}
          className={`flex items-center gap-2 px-4 py-1.5 rounded-lg text-sm font-bold transition-all active:scale-95 ${isRecording ? 'bg-red-500 hover:bg-red-600 animate-pulse' : 'bg-gray-700 hover:bg-gray-600'}`}
        >
          <Download size={16} /> {isRecording ? 'Stop Recording' : 'Record'}
        </button>

        <button 
          onClick={handlePlayFile}
          disabled={isPlaying}
          className={`flex items-center gap-2 bg-gray-700 hover:bg-gray-600 px-3 py-1.5 rounded-lg text-sm font-medium transition-all ${isPlaying ? 'opacity-50 cursor-not-allowed' : ''}`}
        >
          <FileVideo size={16} /> {isPlaying ? 'Playing...' : 'Play File'}
        </button>

        <div className="flex-1" />

        <div className="flex items-center gap-2 bg-[#111] px-3 py-1 rounded-full border border-gray-700">
          <span className="text-xs text-gray-500">Zoom</span>
          <input
            type="range"
            min="0.1"
            max="5"
            step="0.1"
            value={zoom}
            onChange={(e) => setZoom(Number(e.target.value))}
            className="w-24 h-1 bg-gray-800 rounded-lg appearance-none cursor-pointer accent-blue-500"
          />
          <span className="text-xs font-mono w-8 text-blue-400">{zoom.toFixed(1)}x</span>
        </div>
      </div>

      <div className="flex gap-6 w-full max-w-6xl">
        {/* Main View */}
        <div className="flex-1 flex flex-col gap-4">
          <PointCloudView points={points} zoom={zoom} onPointSelect={setSelectedPoint} />

          {/* Measurement Info */}
          <div className="bg-[#222] p-4 rounded-xl border border-gray-800 flex items-center gap-8 shadow-2xl">
            <div className="flex flex-col">
              <span className="text-xs text-gray-500 uppercase font-bold tracking-tighter">Distance</span>
              <span className="text-2xl font-mono text-blue-400">
                {selectedPoint ? Math.sqrt(selectedPoint.x ** 2 + selectedPoint.y ** 2).toFixed(3) : "---"} <small className="text-sm text-gray-600">m</small>
              </span>
            </div>
            <div className="flex flex-col">
              <span className="text-xs text-gray-500 uppercase font-bold tracking-tighter">Angle</span>
              <span className="text-2xl font-mono text-green-400">
                {selectedPoint ? (Math.atan2(-selectedPoint.x, selectedPoint.y) * 180 / Math.PI).toFixed(2) : "---"} <small className="text-sm text-gray-600">°</small>
              </span>
            </div>
            <div className="flex flex-col">
              <span className="text-xs text-gray-500 uppercase font-bold tracking-tighter">Coordinates (X, Y)</span>
              <span className="text-lg font-mono text-gray-300">
                {selectedPoint ? `${selectedPoint.x.toFixed(3)}, ${selectedPoint.y.toFixed(3)}` : "---"}
              </span>
            </div>
            {selectedPoint && (
              <button
                onClick={() => setSelectedPoint(null)}
                className="ml-auto text-xs text-gray-500 hover:text-gray-300 underline"
              >
                Clear
              </button>
            )}
          </div>

          <div className="flex gap-4">
            <div className="px-4 py-2 bg-[#1a1a1a] border border-gray-800 rounded-lg text-xs font-mono text-green-400 shadow-inner">
              Points: {points.length}
            </div>
            <div className={`px-4 py-2 rounded-lg text-xs font-bold uppercase tracking-widest border ${isConnected ? 'bg-green-900/20 text-green-500 border-green-800' : 'bg-red-900/20 text-red-500 border-red-800'}`}>
              {isConnected ? 'Live' : 'Offline'}
            </div>
          </div>
        </div>

        {/* Sidebar History */}
        <div className="w-80 flex flex-col bg-[#1a1a1a] border border-gray-800 rounded-xl overflow-hidden shadow-2xl">
          <div className="p-3 bg-[#222] border-b border-gray-800 flex justify-between items-center">
            <span className="text-xs font-black uppercase text-gray-500">History</span>
            <button 
              onClick={() => setHistory([])}
              className="text-[10px] text-gray-400 hover:text-white transition-colors"
            >
              Clear
            </button>
          </div>
          <div className="flex-1 overflow-y-auto p-2 font-mono text-[11px] space-y-1">
            {history.map((log, i) => (
              <div key={i} className="text-green-800 border-b border-gray-900 pb-1">
                {log}
              </div>
            ))}
            {history.length === 0 && (
              <div className="text-gray-600 italic text-center mt-10">No events yet</div>
            )}
          </div>
        </div>
      </div>
    </main>
  );
}
