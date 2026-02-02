# ui_components.py
import math
from PySide6.QtCore import Qt, Signal, QPointF
from PySide6.QtGui import QPainter, QPen, QBrush, QColor, QFont, QWheelEvent
from PySide6.QtWidgets import (
    QGraphicsView, QGraphicsScene, QGraphicsEllipseItem,
    QGraphicsLineItem, QGraphicsTextItem
)
from config import CONFIG

class PointCloudView(QGraphicsView):
    distanceMeasured = Signal(str)
    pointSelected = Signal(tuple)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setScene(QGraphicsScene(self))
        self.setRenderHint(QPainter.Antialiasing)
        self.setRenderHint(QPainter.SmoothPixmapTransform)

        self.scale_factor = CONFIG["SCALE_FACTOR"]
        self.origin_offset = QPointF(500, 500) # 居中一点

        self.points = []
        self.frozen = False
        self.selected = []
        self.measure_items = []
        self.point_group = None

        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorViewCenter)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setDragMode(QGraphicsView.NoDrag)

        self._draw_coordinate_system()

    def _draw_coordinate_system(self):
        scene = self.scene()
        scene.clear()

        pen_grid = QPen(QColor(60, 60, 60), 0.5)
        # 根据配置增加方格尺寸 60x60
        grid_range = CONFIG["GRID_SIZE"] // 2

        for i in range(-grid_range, grid_range + 1):
            scene.addLine(
                -grid_range * self.scale_factor + self.origin_offset.x(),
                i * self.scale_factor + self.origin_offset.y(),
                grid_range * self.scale_factor + self.origin_offset.x(),
                i * self.scale_factor + self.origin_offset.y(),
                pen_grid
            )
            scene.addLine(
                i * self.scale_factor + self.origin_offset.x(),
                -grid_range * self.scale_factor + self.origin_offset.y(),
                i * self.scale_factor + self.origin_offset.y(),
                grid_range * self.scale_factor + self.origin_offset.y(),
                pen_grid
            )

        # 轴向
        scene.addLine(
            -grid_range * self.scale_factor + self.origin_offset.x(),
            self.origin_offset.y(),
            grid_range * self.scale_factor + self.origin_offset.x(),
            self.origin_offset.y(),
            QPen(QColor(200, 50, 50), 2)
        )
        scene.addLine(
            self.origin_offset.x(),
            -grid_range * self.scale_factor + self.origin_offset.y(),
            self.origin_offset.x(),
            grid_range * self.scale_factor + self.origin_offset.y(),
            QPen(QColor(50, 200, 50), 2)
        )

        origin = scene.addEllipse(
            self.origin_offset.x() - 4, self.origin_offset.y() - 4, 8, 8,
            QPen(Qt.yellow, 2), QBrush(Qt.yellow)
        )
        origin.setZValue(100)

    def update_points(self, points):
        if self.frozen: return
        self.points = points
        if self.point_group: self.scene().removeItem(self.point_group)

        self.point_group = self.scene().createItemGroup([])
        self.point_group.setZValue(1)

        for x, y in points:
            scene_x = x * self.scale_factor + self.origin_offset.x()
            scene_y = -y * self.scale_factor + self.origin_offset.y()
            ellipse = QGraphicsEllipseItem(scene_x - 1.0, scene_y - 1.0, 2.0, 2.0)
            ellipse.setBrush(QBrush(QColor(0, 255, 0)))
            ellipse.setPen(Qt.NoPen)
            self.point_group.addToGroup(ellipse)

        # 动态调整场景大小以适应 60x60
        self.setSceneRect(
            self.origin_offset.x() - 35 * self.scale_factor,
            self.origin_offset.y() - 35 * self.scale_factor,
            70 * self.scale_factor,
            70 * self.scale_factor
        )

    def clear_selection(self):
        for item in self.measure_items:
            try: self.scene().removeItem(item)
            except: pass
        self.measure_items.clear()
        self.selected.clear()

    def find_nearest_point(self, scene_x, scene_y):
        radar_x = (scene_x - self.origin_offset.x()) / self.scale_factor
        radar_y = -(scene_y - self.origin_offset.y()) / self.scale_factor
        min_dist = float('inf')
        nearest = None
        for x, y in self.points:
            dx, dy = x - radar_x, y - radar_y
            dist_sq = dx * dx + dy * dy
            if dist_sq < min_dist and dist_sq < 0.04:
                min_dist, nearest = dist_sq, (x, y)
        return nearest

    def mouseDoubleClickEvent(self, event):
        if not self.frozen or event.button() != Qt.LeftButton:
            return super().mouseDoubleClickEvent(event)
        scene_pos = self.mapToScene(event.position().toPoint())
        nearest = self.find_nearest_point(scene_pos.x(), scene_pos.y())
        if not nearest: return
        if len(self.selected) >= 2: self.clear_selection()
        self.selected.append(nearest)
        x, y = nearest
        scene_x, scene_y = x * self.scale_factor + self.origin_offset.x(), -y * self.scale_factor + self.origin_offset.y()

        marker = QGraphicsEllipseItem(scene_x - 5, scene_y - 5, 10, 10)
        marker.setBrush(QBrush(QColor(255, 50, 50)))
        marker.setPen(QPen(Qt.white, 1.5))
        marker.setZValue(50)
        self.scene().addItem(marker)
        self.measure_items.append(marker)

        label = QGraphicsTextItem(f"P{len(self.selected)}")
        label.setDefaultTextColor(Qt.yellow)
        label.setFont(QFont("Segoe UI", 10, QFont.Bold))
        label.setPos(scene_x + 8, scene_y - 15)
        label.setZValue(50)
        self.scene().addItem(label)
        self.measure_items.append(label)

        if len(self.selected) == 2: self.draw_distance()
        self.pointSelected.emit((len(self.selected), x, y))

    def draw_distance(self):
        (x1, y1), (x2, y2) = self.selected
        p1 = QPointF(x1 * self.scale_factor + self.origin_offset.x(), -y1 * self.scale_factor + self.origin_offset.y())
        p2 = QPointF(x2 * self.scale_factor + self.origin_offset.x(), -y2 * self.scale_factor + self.origin_offset.y())
        line = QGraphicsLineItem(p1.x(), p1.y(), p2.x(), p2.y())
        line.setPen(QPen(QColor(255, 100, 100), 2.5, Qt.DashLine))
        line.setZValue(40)
        self.scene().addItem(line)
        self.measure_items.append(line)
        dist = math.hypot(x2 - x1, y2 - y1)
        mid_x, mid_y = (p1.x() + p2.x()) / 2, (p1.y() + p2.y()) / 2
        text = QGraphicsTextItem(f"{dist:.3f} m")
        text.setDefaultTextColor(Qt.white)
        text.setFont(QFont("Segoe UI", 11, QFont.Bold))
        bg = self.scene().addRect(mid_x + 3, mid_y - 17, 80, 25, Qt.NoPen, QBrush(QColor(0,0,0,150)))
        bg.setZValue(39)
        self.measure_items.extend([bg, text])
        text.setPos(mid_x + 5, mid_y - 15)
        text.setZValue(40)
        self.scene().addItem(text)
        self.distanceMeasured.emit(f"P1({x1:.2f},{y1:.2f}) → P2({x2:.2f},{y2:.2f}) = {dist:.3f} m")

    def wheelEvent(self, event: QWheelEvent):
        old_pos = self.mapToScene(event.position().toPoint())
        factor = 1.25 if event.angleDelta().y() > 0 else 0.8
        self.scale(factor, factor)
        new_pos = self.mapToScene(event.position().toPoint())
        self.translate((new_pos - old_pos).x(), (new_pos - old_pos).y())
        event.accept()

    def toggle_freeze(self, frozen):
        self.frozen = frozen
        self.setDragMode(QGraphicsView.ScrollHandDrag if frozen else QGraphicsView.NoDrag)
        
        if not frozen:
            # 当从冻结状态恢复到实时更新时，清除所有测量标记
            self.clear_selection()
            
            # 恢复默认视角（可选：如果不希望恢复视角，可以注释掉下面两行）
            if self.transform().m11() != 1.0:
                self.resetTransform()
                self.centerOn(self.origin_offset)
