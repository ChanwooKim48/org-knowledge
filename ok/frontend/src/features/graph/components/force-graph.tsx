"use client";

import { forwardRef, useCallback, useEffect, useImperativeHandle, useRef, useState } from "react";
import type { GraphNode, GraphEdge, SimNode } from "@/features/graph/types";

// Entity type → color
const TYPE_COLORS: Record<string, string> = {
  person: "#FA6600",   // ok-orange
  project: "#009CA5",  // ok-teal
  decision: "#21364E", // ok-navy
  event: "#F8B62B",    // ok-warning
};

const NODE_RADIUS = 6;
const LABEL_FONT = "11px Inter, sans-serif";

export interface ForceGraphHandle {
  resetView: () => void;
  focusNode: (nodeId: string) => void;
}

interface ForceGraphProps {
  nodes: GraphNode[];
  edges: GraphEdge[];
  width: number;
  height: number;
  selectedNodeId?: string | null;
  highlightNodeId?: string | null;
  onNodeClick?: (node: GraphNode) => void;
  onEdgeClick?: (edge: GraphEdge, sourceNode: SimNode, targetNode: SimNode) => void;
}

export const ForceGraph = forwardRef<ForceGraphHandle, ForceGraphProps>(
  function ForceGraph({ nodes, edges, width, height, selectedNodeId, highlightNodeId, onNodeClick, onEdgeClick }, ref) {
    const canvasRef = useRef<HTMLCanvasElement>(null);
    const simNodesRef = useRef<SimNode[]>([]);
    const rafRef = useRef<number>(0);
    const [hoveredNode, setHoveredNode] = useState<SimNode | null>(null);
    const [dragNode, setDragNode] = useState<SimNode | null>(null);
    const dragOffsetRef = useRef({ x: 0, y: 0 });
    const tickCountRef = useRef(0);

    // Camera pan/zoom
    const cameraRef = useRef({ x: 0, y: 0, zoom: 1 });
    const isPanningRef = useRef(false);
    const panStartRef = useRef({ x: 0, y: 0, cx: 0, cy: 0 });

    // Initialize simulation nodes
    useEffect(() => {
      const cx = width / 2;
      const cy = height / 2;
      simNodesRef.current = nodes.map((n) => ({
        ...n,
        x: cx + (Math.random() - 0.5) * Math.min(width, 400),
        y: cy + (Math.random() - 0.5) * Math.min(height, 400),
        vx: 0,
        vy: 0,
      }));
      tickCountRef.current = 0;
    }, [nodes, width, height]);

    // Build adjacency for quick lookup
    const edgeIndex = useRef<Map<string, string[]>>(new Map());
    useEffect(() => {
      const idx = new Map<string, string[]>();
      for (const e of edges) {
        if (!idx.has(e.source)) idx.set(e.source, []);
        if (!idx.has(e.target)) idx.set(e.target, []);
        idx.get(e.source)!.push(e.target);
        idx.get(e.target)!.push(e.source);
      }
      edgeIndex.current = idx;
    }, [edges]);

    // Expose reset and focus methods
    useImperativeHandle(ref, () => ({
      resetView: () => {
        cameraRef.current = { x: 0, y: 0, zoom: 1 };
        tickCountRef.current = 0;
        // Re-randomize positions
        const cx = width / 2;
        const cy = height / 2;
        for (const node of simNodesRef.current) {
          node.x = cx + (Math.random() - 0.5) * Math.min(width, 400);
          node.y = cy + (Math.random() - 0.5) * Math.min(height, 400);
          node.vx = 0;
          node.vy = 0;
        }
      },
      focusNode: (nodeId: string) => {
        const node = simNodesRef.current.find((n) => n.id === nodeId);
        if (!node) return;
        const cam = cameraRef.current;
        cam.zoom = 1.5;
        cam.x = width / 2 - node.x * cam.zoom;
        cam.y = height / 2 - node.y * cam.zoom;
      },
    }), [width, height]);

    // Force simulation tick — settles quickly
    const tick = useCallback(() => {
      const sn = simNodesRef.current;
      if (sn.length === 0) return;

      tickCountRef.current++;
      // Decay multiplier: forces weaken over time so graph settles
      const decay = Math.max(0, 1 - tickCountRef.current / 300);
      if (decay <= 0) return; // Fully settled

      const cx = width / 2;
      const cy = height / 2;
      const nodeMap = new Map(sn.map((n) => [n.id, n]));

      for (const node of sn) {
        // Center gravity
        node.vx += (cx - node.x) * 0.001 * decay;
        node.vy += (cy - node.y) * 0.001 * decay;

        // Repulsion (skip if too many nodes)
        if (sn.length <= 300) {
          for (const other of sn) {
            if (node.id === other.id) continue;
            const dx = node.x - other.x;
            const dy = node.y - other.y;
            const dist = Math.sqrt(dx * dx + dy * dy) || 1;
            if (dist < 200) {
              const force = (600 / (dist * dist)) * decay;
              node.vx += (dx / dist) * force;
              node.vy += (dy / dist) * force;
            }
          }
        }
      }

      // Spring forces along edges
      for (const e of edges) {
        const s = nodeMap.get(e.source);
        const t = nodeMap.get(e.target);
        if (!s || !t) continue;
        const dx = t.x - s.x;
        const dy = t.y - s.y;
        const dist = Math.sqrt(dx * dx + dy * dy) || 1;
        const targetDist = 100;
        const force = (dist - targetDist) * 0.008 * decay;
        const fx = (dx / dist) * force;
        const fy = (dy / dist) * force;
        s.vx += fx;
        s.vy += fy;
        t.vx -= fx;
        t.vy -= fy;
      }

      // Apply velocity with heavy damping
      for (const node of sn) {
        if (dragNode && node.id === dragNode.id) continue;
        node.vx *= 0.75;
        node.vy *= 0.75;
        node.x += node.vx;
        node.y += node.vy;
      }
    }, [width, height, edges, dragNode]);

    // Get edges connected to a node
    const getNodeEdges = useCallback(
      (nodeId: string) => edges.filter((e) => e.source === nodeId || e.target === nodeId),
      [edges]
    );

    // Render loop
    useEffect(() => {
      const canvas = canvasRef.current;
      if (!canvas) return;
      const ctx = canvas.getContext("2d");
      if (!ctx) return;

      let running = true;

      const render = () => {
        if (!running) return;
        tick();

        const dpr = window.devicePixelRatio || 1;
        canvas.width = width * dpr;
        canvas.height = height * dpr;
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

        const cam = cameraRef.current;
        ctx.clearRect(0, 0, width, height);
        ctx.save();
        ctx.translate(cam.x, cam.y);
        ctx.scale(cam.zoom, cam.zoom);

        const sn = simNodesRef.current;
        const nodeMap = new Map(sn.map((n) => [n.id, n]));

        // Determine highlighted edges (connected to selected or highlighted node)
        const activeNodeId = selectedNodeId || highlightNodeId;
        const activeEdgeSet = new Set<string>();
        const connectedNodeSet = new Set<string>();
        if (activeNodeId) {
          connectedNodeSet.add(activeNodeId);
          for (const e of edges) {
            if (e.source === activeNodeId || e.target === activeNodeId) {
              activeEdgeSet.add(e.id);
              connectedNodeSet.add(e.source);
              connectedNodeSet.add(e.target);
            }
          }
        }

        // Draw edges
        for (const e of edges) {
          const s = nodeMap.get(e.source);
          const t = nodeMap.get(e.target);
          if (!s || !t) continue;

          const isActive = activeEdgeSet.has(e.id);
          ctx.strokeStyle = isActive ? "rgba(100,100,100,0.7)" : "rgba(150,150,150,0.15)";
          ctx.lineWidth = isActive ? 2 : 1;
          ctx.beginPath();
          ctx.moveTo(s.x, s.y);
          ctx.lineTo(t.x, t.y);
          ctx.stroke();

          // Draw edge label if active
          if (isActive && cam.zoom >= 0.6) {
            const mx = (s.x + t.x) / 2;
            const my = (s.y + t.y) / 2;
            ctx.font = "9px Inter, sans-serif";
            ctx.textAlign = "center";
            ctx.textBaseline = "middle";
            ctx.fillStyle = "rgba(80,80,80,0.8)";
            ctx.fillText(e.relationship_type.replace(/_/g, " "), mx, my - 6);
          }
        }

        // Draw nodes
        for (const node of sn) {
          const color = TYPE_COLORS[node.entity_type] || "#6B6B6B";
          const isHovered = hoveredNode?.id === node.id;
          const isSelected = selectedNodeId === node.id;
          const isHighlighted = highlightNodeId === node.id;
          const isDimmed = activeNodeId && !connectedNodeSet.has(node.id);

          const r = isHovered || isSelected || isHighlighted ? NODE_RADIUS + 3 : NODE_RADIUS;

          ctx.beginPath();
          ctx.arc(node.x, node.y, r, 0, Math.PI * 2);
          ctx.fillStyle = isDimmed ? `${color}40` : color;
          ctx.fill();

          if (isSelected || isHighlighted) {
            ctx.strokeStyle = "#ffffff";
            ctx.lineWidth = 2;
            ctx.stroke();
            ctx.strokeStyle = color;
            ctx.lineWidth = 3;
            ctx.stroke();
          } else if (isHovered) {
            ctx.strokeStyle = color;
            ctx.lineWidth = 2;
            ctx.stroke();
          }
        }

        // Draw labels
        ctx.font = LABEL_FONT;
        ctx.textAlign = "center";
        ctx.textBaseline = "top";
        for (const node of sn) {
          const isHovered = hoveredNode?.id === node.id;
          const isSelected = selectedNodeId === node.id;
          const isHighlighted = highlightNodeId === node.id;
          const isDimmed = activeNodeId && !connectedNodeSet.has(node.id);

          if (cam.zoom >= 0.8 || isHovered || isSelected || isHighlighted) {
            ctx.fillStyle = isDimmed
              ? "rgba(100,100,100,0.3)"
              : isHovered || isSelected || isHighlighted
                ? "#272B2F"
                : "rgba(100,100,100,0.8)";
            ctx.fillText(
              node.name.length > 20 ? node.name.slice(0, 18) + "…" : node.name,
              node.x,
              node.y + NODE_RADIUS + 4
            );
          }
        }

        ctx.restore();
        rafRef.current = requestAnimationFrame(render);
      };

      rafRef.current = requestAnimationFrame(render);
      return () => {
        running = false;
        cancelAnimationFrame(rafRef.current);
      };
    }, [width, height, edges, tick, hoveredNode, selectedNodeId, highlightNodeId]);

    // Screen → world coordinate conversion
    const screenToWorld = useCallback((sx: number, sy: number) => {
      const cam = cameraRef.current;
      return {
        x: (sx - cam.x) / cam.zoom,
        y: (sy - cam.y) / cam.zoom,
      };
    }, []);

    const findNodeAt = useCallback((wx: number, wy: number) => {
      const sn = simNodesRef.current;
      for (let i = sn.length - 1; i >= 0; i--) {
        const dx = sn[i].x - wx;
        const dy = sn[i].y - wy;
        if (dx * dx + dy * dy < (NODE_RADIUS + 4) ** 2) return sn[i];
      }
      return null;
    }, []);

    const findEdgeAt = useCallback(
      (wx: number, wy: number) => {
        const sn = simNodesRef.current;
        const nodeMap = new Map(sn.map((n) => [n.id, n]));
        for (const e of edges) {
          const s = nodeMap.get(e.source);
          const t = nodeMap.get(e.target);
          if (!s || !t) continue;
          // Point-to-line distance
          const dx = t.x - s.x;
          const dy = t.y - s.y;
          const len = Math.sqrt(dx * dx + dy * dy);
          if (len === 0) continue;
          const proj = ((wx - s.x) * dx + (wy - s.y) * dy) / (len * len);
          if (proj < 0 || proj > 1) continue;
          const px = s.x + proj * dx;
          const py = s.y + proj * dy;
          const dist = Math.sqrt((wx - px) ** 2 + (wy - py) ** 2);
          if (dist < 8) return { edge: e, source: s, target: t };
        }
        return null;
      },
      [edges]
    );

    const handleMouseMove = useCallback(
      (e: React.MouseEvent<HTMLCanvasElement>) => {
        const rect = canvasRef.current!.getBoundingClientRect();
        const sx = e.clientX - rect.left;
        const sy = e.clientY - rect.top;
        const { x, y } = screenToWorld(sx, sy);

        if (dragNode) {
          dragNode.x = x + dragOffsetRef.current.x;
          dragNode.y = y + dragOffsetRef.current.y;
          dragNode.vx = 0;
          dragNode.vy = 0;
          return;
        }

        if (isPanningRef.current) {
          cameraRef.current.x = panStartRef.current.cx + (e.clientX - panStartRef.current.x);
          cameraRef.current.y = panStartRef.current.cy + (e.clientY - panStartRef.current.y);
          return;
        }

        const node = findNodeAt(x, y);
        setHoveredNode(node);
        canvasRef.current!.style.cursor = node ? "pointer" : "grab";
      },
      [dragNode, screenToWorld, findNodeAt]
    );

    const handleMouseDown = useCallback(
      (e: React.MouseEvent<HTMLCanvasElement>) => {
        const rect = canvasRef.current!.getBoundingClientRect();
        const sx = e.clientX - rect.left;
        const sy = e.clientY - rect.top;
        const { x, y } = screenToWorld(sx, sy);

        const node = findNodeAt(x, y);
        if (node) {
          dragOffsetRef.current = { x: node.x - x, y: node.y - y };
          setDragNode(node);
          canvasRef.current!.style.cursor = "grabbing";
        } else {
          isPanningRef.current = true;
          panStartRef.current = { x: e.clientX, y: e.clientY, cx: cameraRef.current.x, cy: cameraRef.current.y };
          canvasRef.current!.style.cursor = "grabbing";
        }
      },
      [screenToWorld, findNodeAt]
    );

    const handleMouseUp = useCallback(
      (e: React.MouseEvent<HTMLCanvasElement>) => {
        const rect = canvasRef.current!.getBoundingClientRect();
        const sx = e.clientX - rect.left;
        const sy = e.clientY - rect.top;
        const { x, y } = screenToWorld(sx, sy);

        if (dragNode && !isPanningRef.current) {
          const node = findNodeAt(x, y);
          if (node && onNodeClick) onNodeClick(node);
        } else if (!dragNode && !isPanningRef.current) {
          // Clicked empty space — check for edge click
          const hit = findEdgeAt(x, y);
          if (hit && onEdgeClick) onEdgeClick(hit.edge, hit.source, hit.target);
        }

        setDragNode(null);
        isPanningRef.current = false;
        canvasRef.current!.style.cursor = "grab";
      },
      [dragNode, onNodeClick, onEdgeClick, screenToWorld, findNodeAt, findEdgeAt]
    );

    const handleWheel = useCallback((e: React.WheelEvent<HTMLCanvasElement>) => {
      e.preventDefault();
      const cam = cameraRef.current;
      const rect = canvasRef.current!.getBoundingClientRect();
      const mx = e.clientX - rect.left;
      const my = e.clientY - rect.top;

      const zoomFactor = e.deltaY > 0 ? 0.92 : 1.08;
      const newZoom = Math.max(0.2, Math.min(5, cam.zoom * zoomFactor));

      cam.x = mx - ((mx - cam.x) / cam.zoom) * newZoom;
      cam.y = my - ((my - cam.y) / cam.zoom) * newZoom;
      cam.zoom = newZoom;
    }, []);

    return (
      <canvas
        ref={canvasRef}
        style={{ width, height }}
        className="rounded-lg border border-border bg-card"
        onMouseMove={handleMouseMove}
        onMouseDown={handleMouseDown}
        onMouseUp={handleMouseUp}
        onMouseLeave={() => {
          setDragNode(null);
          isPanningRef.current = false;
          setHoveredNode(null);
        }}
        onWheel={handleWheel}
      />
    );
  }
);
