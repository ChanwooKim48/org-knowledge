"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Loader2, Network, RotateCcw, Search, X, FileText, ArrowRight, Trash2 } from "lucide-react";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { useGraphOverview } from "@/features/graph/hooks/use-graph-overview";
import { useDeleteEntity, useClearAllEntities } from "@/features/graph/hooks/use-delete-entity";
import { ForceGraph } from "@/features/graph/components/force-graph";
import type { ForceGraphHandle } from "@/features/graph/components/force-graph";
import type { GraphNode, GraphEdge, SimNode } from "@/features/graph/types";
import { toastSuccess, toastError } from "@/lib/utils/toast";

const TYPE_LABELS: Record<string, { label: string; color: string }> = {
  person: { label: "Person", color: "#FA6600" },
  project: { label: "Project", color: "#009CA5" },
  decision: { label: "Decision", color: "#21364E" },
  event: { label: "Event", color: "#F8B62B" },
};

export function GraphViewer() {
  const { data, isLoading, isError } = useGraphOverview();
  const { mutateAsync: deleteEntity } = useDeleteEntity();
  const { mutateAsync: clearAll } = useClearAllEntities();
  const containerRef = useRef<HTMLDivElement>(null);
  const graphRef = useRef<ForceGraphHandle>(null);
  const [dimensions, setDimensions] = useState({ width: 800, height: 500 });
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null);
  const [selectedEdge, setSelectedEdge] = useState<{ edge: GraphEdge; sourceName: string; targetName: string } | null>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [highlightNodeId, setHighlightNodeId] = useState<string | null>(null);
  const searchInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;

    const observer = new ResizeObserver((entries) => {
      const entry = entries[0];
      if (entry) {
        setDimensions({
          width: Math.floor(entry.contentRect.width),
          height: Math.max(400, Math.floor(window.innerHeight - 300)),
        });
      }
    });
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  // Search results
  const searchResults = useMemo(() => {
    if (!data || searchQuery.length < 2) return [];
    const q = searchQuery.toLowerCase();
    return data.nodes
      .filter((n) => n.name.toLowerCase().includes(q) || n.description?.toLowerCase().includes(q))
      .slice(0, 8);
  }, [data, searchQuery]);

  const handleNodeClick = useCallback((node: GraphNode) => {
    setSelectedEdge(null);
    setSelectedNode((prev) => (prev?.id === node.id ? null : node));
  }, []);

  const handleEdgeClick = useCallback(
    (edge: GraphEdge, sourceNode: SimNode, targetNode: SimNode) => {
      setSelectedNode(null);
      setSelectedEdge({
        edge,
        sourceName: sourceNode.name,
        targetName: targetNode.name,
      });
    },
    []
  );

  const handleSearchSelect = useCallback(
    (node: GraphNode) => {
      setSearchQuery("");
      setSelectedNode(node);
      setSelectedEdge(null);
      setHighlightNodeId(node.id);
      graphRef.current?.focusNode(node.id);
      // Clear highlight after 3s
      setTimeout(() => setHighlightNodeId(null), 3000);
    },
    []
  );

  const handleReset = useCallback(() => {
    graphRef.current?.resetView();
    setSelectedNode(null);
    setSelectedEdge(null);
    setHighlightNodeId(null);
    setSearchQuery("");
  }, []);

  const handleDeleteNode = useCallback(
    async (node: GraphNode) => {
      try {
        await deleteEntity(node.id);
        setSelectedNode(null);
        toastSuccess(`Deleted "${node.name}"`);
      } catch {
        toastError("Failed to delete entity");
      }
    },
    [deleteEntity]
  );

  const handleClearAll = useCallback(async () => {
    if (!confirm("Delete ALL entities and relationships? This cannot be undone.")) return;
    try {
      await clearAll();
      setSelectedNode(null);
      setSelectedEdge(null);
      toastSuccess("All entities cleared");
    } catch {
      toastError("Failed to clear entities");
    }
  }, [clearAll]);

  // Get edges connected to selected node
  const connectedEdges = useMemo(() => {
    if (!data || !selectedNode) return [];
    return data.edges.filter((e) => e.source === selectedNode.id || e.target === selectedNode.id);
  }, [data, selectedNode]);

  // Map node ids to names for display
  const nodeNameMap = useMemo(() => {
    if (!data) return new Map<string, string>();
    return new Map(data.nodes.map((n) => [n.id, n.name]));
  }, [data]);

  if (isLoading) {
    return (
      <div className="flex items-center justify-center gap-2 py-20 text-muted-foreground">
        <Loader2 className="size-5 animate-spin" />
        Loading graph…
      </div>
    );
  }

  if (isError) {
    return (
      <p className="py-20 text-center text-muted-foreground">
        Failed to load graph. Is the backend running?
      </p>
    );
  }

  if (!data || data.nodes.length === 0) {
    return (
      <div className="flex flex-col items-center gap-3 py-20 text-muted-foreground">
        <Network className="size-10" />
        <p>No entities in the graph yet. Upload some documents first.</p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* Toolbar: stats, search, reset */}
      <div className="flex flex-wrap items-center gap-3">
        {/* Stats */}
        <div className="flex items-center gap-3 text-body-small text-muted-foreground">
          <span>{data.total_entities} entities</span>
          <span>{data.total_relationships} relationships</span>
        </div>

        {/* Search */}
        <div className="relative ml-auto">
          <Search className="absolute left-2.5 top-1/2 size-3.5 -translate-y-1/2 text-muted-foreground" />
          <input
            ref={searchInputRef}
            type="text"
            placeholder="Search nodes..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="h-8 w-52 rounded-md border border-border bg-card pl-8 pr-8 text-sm outline-none focus:border-ok-orange/50 focus:ring-1 focus:ring-ok-orange/30"
          />
          {searchQuery && (
            <button
              onClick={() => setSearchQuery("")}
              className="absolute right-2 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground"
            >
              <X className="size-3.5" />
            </button>
          )}

          {/* Search dropdown */}
          {searchResults.length > 0 && (
            <div className="absolute right-0 top-full z-10 mt-1 w-72 rounded-md border border-border bg-card shadow-lg">
              {searchResults.map((node) => (
                <button
                  key={node.id}
                  onClick={() => handleSearchSelect(node)}
                  className="flex w-full items-center gap-2 px-3 py-2 text-left text-sm hover:bg-muted/50"
                >
                  <span
                    className="inline-block size-2 shrink-0 rounded-full"
                    style={{ backgroundColor: TYPE_LABELS[node.entity_type]?.color || "#6B6B6B" }}
                  />
                  <span className="truncate font-medium">{node.name}</span>
                  <span className="ml-auto shrink-0 text-xs text-muted-foreground">
                    {node.entity_type}
                  </span>
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Reset button */}
        <Button variant="outline" size="sm" onClick={handleReset} className="h-8 gap-1.5">
          <RotateCcw className="size-3.5" />
          Reset
        </Button>

        {/* Clear all button */}
        <Button variant="outline" size="sm" onClick={handleClearAll} className="h-8 gap-1.5 text-destructive hover:text-destructive">
          <Trash2 className="size-3.5" />
          Clear All
        </Button>

        {/* Legend */}
        <div className="flex items-center gap-3">
          {Object.entries(TYPE_LABELS).map(([key, { label, color }]) => (
            <span key={key} className="flex items-center gap-1 text-xs text-muted-foreground">
              <span className="inline-block size-2 rounded-full" style={{ backgroundColor: color }} />
              {label}
            </span>
          ))}
        </div>
      </div>

      {/* Graph canvas */}
      <div ref={containerRef} className="w-full">
        <ForceGraph
          ref={graphRef}
          nodes={data.nodes}
          edges={data.edges}
          width={dimensions.width}
          height={dimensions.height}
          selectedNodeId={selectedNode?.id}
          highlightNodeId={highlightNodeId}
          onNodeClick={handleNodeClick}
          onEdgeClick={handleEdgeClick}
        />
      </div>

      {/* Selected node detail */}
      {selectedNode && (
        <div className="rounded-lg border border-border bg-card p-4 space-y-3">
          <div className="flex items-start justify-between">
            <div>
              <div className="flex items-center gap-2">
                <span
                  className="inline-block size-3 rounded-full"
                  style={{ backgroundColor: TYPE_LABELS[selectedNode.entity_type]?.color || "#6B6B6B" }}
                />
                <span className="text-xs font-medium uppercase tracking-wider text-muted-foreground">
                  {selectedNode.entity_type}
                </span>
              </div>
              <h3 className="mt-1 text-lg font-semibold">{selectedNode.name}</h3>
              {selectedNode.description && (
                <p className="mt-1 text-sm text-muted-foreground">{selectedNode.description}</p>
              )}
            </div>
            <div className="flex items-center gap-1">
              <Button
                variant="ghost"
                size="icon"
                className="size-7 shrink-0 text-destructive hover:text-destructive"
                onClick={() => handleDeleteNode(selectedNode)}
                title="Delete this entity"
              >
                <Trash2 className="size-4" />
              </Button>
              <Button variant="ghost" size="icon" className="size-7 shrink-0" onClick={() => setSelectedNode(null)}>
                <X className="size-4" />
              </Button>
            </div>
          </div>

          {/* Connected relationships */}
          {connectedEdges.length > 0 && (
            <div>
              <h4 className="text-xs font-semibold text-muted-foreground mb-1.5">Relationships ({connectedEdges.length})</h4>
              <div className="space-y-1">
                {connectedEdges.map((e) => {
                  const isSource = e.source === selectedNode.id;
                  const otherName = nodeNameMap.get(isSource ? e.target : e.source) || "Unknown";
                  return (
                    <div key={e.id} className="flex items-center gap-1.5 text-sm">
                      <ArrowRight className={cn("size-3 text-muted-foreground", !isSource && "rotate-180")} />
                      <span className="text-muted-foreground">{e.relationship_type.replace(/_/g, " ")}</span>
                      <span className="font-medium">{otherName}</span>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* Source documents */}
          {selectedNode.sources && selectedNode.sources.length > 0 && (
            <div>
              <h4 className="text-xs font-semibold text-muted-foreground mb-1.5">Source Documents</h4>
              <div className="space-y-1">
                {selectedNode.sources.map((src) => (
                  <div key={src.source_id} className="flex items-center gap-1.5 text-sm text-muted-foreground">
                    <FileText className="size-3 shrink-0" />
                    <span>{src.filename || "Unknown document"}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Selected edge detail */}
      {selectedEdge && (
        <div className="rounded-lg border border-border bg-card p-4">
          <div className="flex items-start justify-between">
            <div>
              <h4 className="text-xs font-semibold text-muted-foreground mb-1">Relationship</h4>
              <div className="flex items-center gap-2 text-sm">
                <span className="font-medium">{selectedEdge.sourceName}</span>
                <ArrowRight className="size-3.5 text-muted-foreground" />
                <span className="font-semibold text-ok-teal">
                  {selectedEdge.edge.relationship_type.replace(/_/g, " ")}
                </span>
                <ArrowRight className="size-3.5 text-muted-foreground" />
                <span className="font-medium">{selectedEdge.targetName}</span>
              </div>
            </div>
            <Button variant="ghost" size="icon" className="size-7 shrink-0" onClick={() => setSelectedEdge(null)}>
              <X className="size-4" />
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
