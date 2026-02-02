# SICK LiDAR Point Cloud Viewer

这是一个基于 PySide6 开发的 SICK 激光雷达点云可视化工具。它可以连接到支持 CoLa-A (ASCII) 协议的 SICK 传感器（如 TiM5xx, LMS1xx 系列），实时显示扫描点云，并提供交互式的测量功能。

## 主要功能

- **实时可视化**: 实时显示 LiDAR 扫描到的点云数据。
- **坐标系显示**: 提供网格和轴向参考（X轴向前，Y轴向左）。
- **交互测量**: 
    - 冻结视图后，双击两个点可计算它们之间的直线距离。
    - 自动保存测量记录到历史列表。
- **视图控制**: 支持鼠标滚轮缩放、拖拽平移。
- **配置灵活**: 支持在界面上动态修改设备 IP 和端口。
- **健壮性**: 具备自动重连机制和完善的日志记录。

## 快速开始

### 环境要求

- Python 3.8+
- PySide6

### 安装依赖

```bash
pip install PySide6
```

### 运行程序

```bash
python main.py --ip 192.168.0.1 --type LMS1XX
```

## 使用指南

1. **连接**: 在工具栏输入 LiDAR 的 IP 地址，选择激光型号 (**LMS5XX** 或 **LMS1XX**)，点击 **Reconnect**。
2. **观察**: 绿色点代表激光反射点。画布显示为 **60x60** 米的网格。
3. **测量**:
    - 点击 **Freeze** 暂停画面。
    - 双击第一个目标点 (P1)。
    - 双击第二个目标点 (P2)。
    - 屏幕将显示距离，并在底部的 **Distance History** 中记录。
4. **录制与播放**:
    - 点击 **Record** 开始录制实时数据，再次点击停止并保存为 JSON 文件。
    - 点击 **Play File** 选择一个已保存的 JSON 文件进行回放。
5. **缩放**: 使用鼠标滚轮或工具栏的 **🔍/🔎** 按钮。

## 项目结构

- `main.py`: 应用程序入口和主窗口逻辑。
- `network.py`: 激光雷达通信与数据解析。
- `ui_components.py`: 自定义图形组件（点云画布）。
- `config.py`: 系统配置与激光规格参数。

## 配置项

你可以在 `qwen_sick_test.py` 顶部的 `CONFIG` 字典中修改默认参数：

```python
CONFIG = {
    "DEFAULT_IP": "192.168.0.1",
    "DEFAULT_PORT": 2111,
    "SCAN_ANGLE_START": -135.0,
    "SCAN_ANGLE_RANGE": 270.0,
    "SCALE_FACTOR": 100.0,
    "RECONNECT_DELAY_MS": 3000,
    "MAX_HISTORY": 50,
}
```
