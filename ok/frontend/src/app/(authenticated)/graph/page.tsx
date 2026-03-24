"use client";

import { GraphViewer } from "@/features/graph";

export default function GraphPage() {
  return (
    <div className="flex flex-1 flex-col px-6 py-8">
      <div className="mx-auto w-full max-w-[1200px]">
        <h1 className="text-h1 font-semibold">Knowledge Graph</h1>
        <p className="mt-2 text-body text-muted-foreground">
          Visualize the entities and relationships extracted from your
          organization&apos;s documents.
        </p>
        <div className="mt-8">
          <GraphViewer />
        </div>
      </div>
    </div>
  );
}
