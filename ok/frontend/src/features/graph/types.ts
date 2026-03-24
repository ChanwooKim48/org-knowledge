export interface GraphNodeSource {
  source_id: string;
  filename: string | null;
}

export interface GraphNode {
  id: string;
  name: string;
  entity_type: string;
  description: string | null;
  sources: GraphNodeSource[];
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  relationship_type: string;
}

export interface GraphOverviewResponse {
  nodes: GraphNode[];
  edges: GraphEdge[];
  total_entities: number;
  total_relationships: number;
}

// Force simulation types
export interface SimNode extends GraphNode {
  x: number;
  y: number;
  vx: number;
  vy: number;
}
