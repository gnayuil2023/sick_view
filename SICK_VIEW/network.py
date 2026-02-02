# network.py
import socket
import math
import time
import logging
import json
import os
from PySide6.QtCore import QThread, Signal
from config import LIDAR_SPECS

logger = logging.getLogger(__name__)

class SickScanThread(QThread):
    # ... (existing SickScanThread remains the same, but I'll add a recording flag if needed, 
    # but actually it's better to handle recording in the main window to decouple data source from storage)
    pointsReady = Signal(list)
    statusUpdated = Signal(str)
    errorOccurred = Signal(str)

    def __init__(self, ip, port, lidar_type="LMS1XX"):
        super().__init__()
        self.ip = ip
        self.port = port
        self.lidar_type = lidar_type
        self.running = True
        self.sock = None
        
        # 几何参数现在由报文动态解析，不再依赖硬编码配置
        self.angle_start = 0.0
        self.step_width = 0.0

    def run(self):
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.settimeout(5.0)
            logger.info(f"Connecting to {self.ip}:{self.port} ({self.lidar_type})...")
            self.sock.connect((self.ip, self.port))
            self.statusUpdated.emit(f"✓ Connected to {self.ip}:{self.port}")

            def send(cmd):
                try:
                    self.sock.sendall(f"\x02{cmd}\x03".encode())
                except Exception as e:
                    logger.error(f"Send error: {e}")
                    self.errorOccurred.emit(f"Send error: {str(e)}")
                    self.running = False

            send("sMN SetAccessMode 03 F4724744")
            time.sleep(0.1)
            send("sMN LMCstartmeas")
            time.sleep(0.1)
            send("sMN Run")
            time.sleep(0.2)
            send("sEN LMDscandata 1")

            buffer = ""
            frame_count = 0

            while self.running:
                try:
                    data = self.sock.recv(16384)
                    if not data:
                        raise ConnectionError("Connection closed by device")

                    buffer += data.decode(errors="ignore")

                    while "\x03" in buffer:
                        raw, buffer = buffer.split("\x03", 1)
                        stx_idx = raw.find("\x02")
                        frame = raw[stx_idx+1:].strip() if stx_idx != -1 else raw.strip()

                        if not frame or "LMDscandata" not in frame:
                            continue

                        parts = frame.split()
                        try:
                            dist_index = -1
                            for i, part in enumerate(parts):
                                if part == "DIST1":
                                    dist_index = i
                                    break
                            
                            if dist_index == -1:
                                continue

                            # 解析 SICK 协议中的几何参数 (CoLa-A)
                            # DIST1 <Scale> <Offset> <StartAngle> <StepWidth> <NumItems>
                            # 提取 Scale (通常为 3F800000 即 1.0) 和 Offset (通常为 0)
                            # 注意：SICK 的 Scale 是 IEEE754 浮点数的 16 进制表示，
                            # 但在大多数 LMS511/LMS141 默认配置下，单位是 mm，Scale 为 1.0
                            # 为保证绝对准确，我们解析 ScaleFactor (32-bit float)
                            import struct
                            scale_hex = parts[dist_index + 1]
                            scale_factor = struct.unpack('!f', bytes.fromhex(scale_hex))[0]
                            offset = int(parts[dist_index + 2], 16)

                            start_angle_raw = int(parts[dist_index + 3], 16)
                            if start_angle_raw > 0x7FFFFFFF:
                                start_angle_raw -= 0x100000000
                            
                            start_angle = start_angle_raw / 10000.0
                            step_width = int(parts[dist_index + 4], 16) / 10000.0
                            num_points = int(parts[dist_index + 5], 16)
                            
                            data_start = dist_index + 6
                            distances_hex = parts[data_start : data_start + num_points]
                            # 距离计算公式：(Value * Scale) + Offset
                            distances = [(int(p, 16) * scale_factor + offset) for p in distances_hex]
                        except (ValueError, IndexError, struct.error) as e:
                            logger.error(f"Parse error: {e}")
                            continue

                        if len(distances) < 10:
                            continue

                        pts = []
                        # 激光雷达坐标系转换: 
                        # LMS511-20100 和 LMS141-15100 的 0度 均位于传感器正前方。
                        # SICK 坐标系：X轴指向前方，Y轴指向左侧。
                        # GUI 映射：GUI 向上对应 X轴，GUI 向左对应 Y轴。
                        for i, d in enumerate(distances):
                            if 0 < d < 80000: # LMS511 最大量程可达 80m
                                r = d / 1000.0
                                curr_angle = start_angle + (i * step_width)
                                rad = math.radians(curr_angle)
                                
                                # 标准 SICK 极坐标到笛卡尔转换
                                # 激光雷达 0度在正前方，对应 Y 轴正向 (向上)
                                # 激光雷达 +90度在左侧，对应 X 轴负向 (向左)
                                # 修正后的映射：
                                x = -r * math.sin(rad) # 正角度在左侧，对应 GUI 坐标系 X 负方向
                                y = r * math.cos(rad)  # 0度在前方，对应 GUI 坐标系 Y 正方向
                                pts.append((x, y))

                        if pts:
                            frame_count += 1
                            if frame_count % 20 == 0:
                                self.statusUpdated.emit(f"✓ Receiving: {len(pts)} pts, frame {frame_count}")
                            self.pointsReady.emit(pts)

                except socket.timeout:
                    continue
                except Exception as e:
                    if self.running:
                        logger.error(f"Receive loop error: {e}")
                        self.errorOccurred.emit(f"Receive error: {str(e)}")
                    break

        except Exception as e:
            logger.error(f"Connection failed: {e}")
            self.errorOccurred.emit(f"Connection failed: {str(e)}")
        finally:
            self._cleanup()

    def _cleanup(self):
        if self.sock:
            try:
                self.sock.shutdown(socket.SHUT_RDWR)
                self.sock.close()
            except:
                pass
            self.sock = None
        self.statusUpdated.emit("⚠ Disconnected")

    def stop(self):
        self.running = False
        self.wait(2000)

class PlaybackThread(QThread):
    """
    点云回放线程。从 JSON 文件读取数据并模拟实时发送。
    """
    pointsReady = Signal(list)
    statusUpdated = Signal(str)
    finishedPlayback = Signal()

    def __init__(self, file_path, fps=15):
        super().__init__()
        self.file_path = file_path
        self.delay = 1.0 / fps
        self.running = True

    def run(self):
        try:
            if not os.path.exists(self.file_path):
                self.statusUpdated.emit(f"✗ File not found: {self.file_path}")
                return

            with open(self.file_path, 'r') as f:
                data = json.load(f)
                frames = data.get("frames", [])
                
            total_frames = len(frames)
            self.statusUpdated.emit(f"▶ Playing: {os.path.basename(self.file_path)} ({total_frames} frames)")

            for i, frame in enumerate(frames):
                if not self.running:
                    break
                
                pts = frame.get("points", [])
                self.pointsReady.emit(pts)
                
                if i % 10 == 0:
                    self.statusUpdated.emit(f"▶ Playback: Frame {i}/{total_frames}")
                
                time.sleep(self.delay)
            
            self.statusUpdated.emit("✓ Playback finished")
            self.finishedPlayback.emit()

        except Exception as e:
            logger.error(f"Playback error: {e}")
            self.statusUpdated.emit(f"✗ Playback error: {str(e)}")
        finally:
            self.running = False

    def stop(self):
        self.running = False
        self.wait(2000)
