"use client";

import React, { useEffect, useRef, useState } from "react";

interface Point {
  x: number;
  y: number;
}

interface PointCloudViewProps {
  points: Point[];
  zoom: number;
  onPointSelect?: (point: Point | null) => void;
}

export const PointCloudView: React.FC<PointCloudViewProps> = ({ points, zoom, onPointSelect }) => {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  const handleCanvasClick = (e: React.MouseEvent<HTMLCanvasElement>) => {
    if (!onPointSelect || !canvasRef.current) return;
    
    const rect = canvasRef.current.getBoundingClientRect();
    const mouseX = e.clientX - rect.left;
    const mouseY = e.clientY - rect.top;

    const width = canvasRef.current.width;
    const height = canvasRef.current.height;
    const centerX = width / 2;
    const centerY = height / 2;
    const scale = 20 * zoom;

    // Convert mouse click back to LIDAR coordinates
    const clickedX = (mouseX - centerX) / scale;
    const clickedY = (centerY - mouseY) / scale;

    // Find nearest point
    let nearestPoint: Point | null = null;
    let minDistance = 0.5; // threshold in meters

    points.forEach(p => {
      const dist = Math.sqrt(Math.pow(p.x - clickedX, 2) + Math.pow(p.y - clickedY, 2));
      if (dist < minDistance) {
        minDistance = dist;
        nearestPoint = p;
      }
    });

    onPointSelect(nearestPoint);
  };

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const width = canvas.width;
    const height = canvas.height;
    const centerX = width / 2;
    const centerY = height / 2;
    const scale = 20 * zoom; // 1m = 20px * zoom

    // Clear background
    ctx.fillStyle = "#1e1e1e";
    ctx.fillRect(0, 0, width, height);

    // Draw Grid
    ctx.strokeStyle = "#333";
    ctx.lineWidth = 1;
    for (let i = -10; i <= 10; i++) {
      // Horizontal
      ctx.beginPath();
      ctx.moveTo(0, centerY + i * scale);
      ctx.lineTo(width, centerY + i * scale);
      ctx.stroke();

      // Vertical
      ctx.beginPath();
      ctx.moveTo(centerX + i * scale, 0);
      ctx.lineTo(centerX + i * scale, height);
      ctx.stroke();
    }

    // Draw Axes
    ctx.strokeStyle = "#555";
    ctx.beginPath();
    ctx.moveTo(centerX, 0); ctx.lineTo(centerX, height);
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(0, centerY); ctx.lineTo(width, centerY);
    ctx.stroke();

    // Draw Origin
    ctx.fillStyle = "yellow";
    ctx.beginPath();
    ctx.arc(centerX, centerY, 4, 0, Math.PI * 2);
    ctx.fill();

    // Draw Points
    ctx.fillStyle = "#00ff00";
    points.forEach((p) => {
      // In GUI: +Y is front (up), -X is left
      // Canvas: Y increases downwards, X increases rightwards
      const canvasX = centerX + p.x * scale;
      const canvasY = centerY - p.y * scale;
      ctx.beginPath();
      ctx.arc(canvasX, canvasY, 1.5, 0, Math.PI * 2);
      ctx.fill();
    });
  }, [points, zoom]);

  return (
    <canvas
      ref={canvasRef}
      width={800}
      height={600}
      onClick={handleCanvasClick}
      className="rounded-lg shadow-xl border border-gray-700 bg-black cursor-crosshair"
    />
  );
};
