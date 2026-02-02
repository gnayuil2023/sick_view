# config.py

LIDAR_SPECS = {
    "LMS511-20100": {
        "DEFAULT_PORT": 2112,
        "DESC": "High performance, 190 deg FOV"
    },
    "LMS141-15100": {
        "DEFAULT_PORT": 2111,
        "DESC": "Compact, 270 deg FOV"
    },
    "LMS5XX": {
        "DEFAULT_PORT": 2112,
    },
    "LMS1XX": {
        "DEFAULT_PORT": 2111,
    }
}

CONFIG = {
    "DEFAULT_IP": "192.168.0.1",
    "DEFAULT_LIDAR_TYPE": "LMS1XX",
    "SCALE_FACTOR": 100.0,
    "RECONNECT_DELAY_MS": 3000,
    "MAX_HISTORY": 50,
    "GRID_SIZE": 60,  # 60x60 方格
}
