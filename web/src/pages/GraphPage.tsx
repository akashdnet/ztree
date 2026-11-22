import React, { useState, useEffect, useMemo, useCallback } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { useTranslation } from 'react-i18next';
import {
  ReactFlow,
  Background,
  Controls,
  MiniMap,
  useNodesState,
  useEdgesState,
  type Node,
  type Edge,
} from '@xyflow/react';

import {
  apiFetch,
  type EgoGraphResponse,
  type ExpandResponse,
  type GraphEdge,
  type GraphNode,
  type PathResponse,
  type PersonResponse,
} from '../api/client';
import { PersonNode, type PersonNodeData } from '../components/graph/PersonNode';
import { InspectorDrawer } from '../components/graph/InspectorDrawer';
import { GraphFilters, type GraphFilterState } from '../components/graph/GraphFilters';
import { PathFinder } from '../components/graph/PathFinder';
import { FamilyTreeView } from '../components/graph/FamilyTreeView';

const nodeTypes = {
  personNode: PersonNode,
};

const EDGE_CATEGORY_COLORS: Record<string, string> = {
  family: '#9333ea', // purple-600
  social: '#3b82f6', // blue-500
  power: '#f59e0b', // amber-500
  business: '#10b981', // emerald-500
  conflict: '#ef4444', // red-500
};

export function GraphPage(): React.ReactElement {
  const { t } = useTranslation();

  // Active view tab: 'ego' | 'path' | 'family'
  const [activeTab, setActiveTab] = useState<'ego' | 'path' | 'family'>('ego');

  // Ego center person selection
  const [centerPersonId, setCenterPersonId] = useState<string>('');
  const [personQuery, setPersonQuery] = useState('');
  const [personCandidates, setPersonCandidates] = useState<PersonResponse[]>([]);
  const [isSearchingPerson, setIsSearchingPerson] = useState(false);

  // Inspector drawer state
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);

  // Path spotlight state
  const [highlightedPath, setHighlightedPath] = useState<PathResponse | null>(null);

  // URL search params for Spotlight navigation from Decision Lab
  const [searchParams] = useSearchParams();
  const paramCenter = searchParams.get('center');
  const paramHighlight = searchParams.get('highlight');
  const [decisionHighlights, setDecisionHighlights] = useState<Set<string> | null>(null);

  useEffect(() => {
    if (paramCenter) {
      setCenterPersonId(paramCenter);
      setFilters((prev) => ({ ...prev, depth: 2 }));
    }
    if (paramHighlight) {
      setDecisionHighlights(new Set(paramHighlight.split(',').filter(Boolean)));
    }
  }, [paramCenter, paramHighlight]);

  // Filter state
  const [filters, setFilters] = useState<GraphFilterState>({
    categories: {
      family: true,
      social: true,
      power: true,
      business: true,
      conflict: true,
    },
    minStrength: 1,
    depth: 1,
    includeEnded: false,
  });

  // 1. Initial ego check: find ego person if none selected
  useEffect(() => {
    if (!centerPersonId) {
      apiFetch<{ items: PersonResponse[] }>('/api/v1/persons?limit=10')
        .then((res) => {
          const ego = (res.items || []).find((p) => p.is_self);
          if (ego) {
            setCenterPersonId(ego.id);
          } else if (res.items && res.items.length > 0) {
            setCenterPersonId(res.items[0].id);
          }
        })
        .catch(() => {});
    }
  }, [centerPersonId]);

  // 2. Debounced search for center person
  useEffect(() => {
    if (!personQuery.trim()) {
      setPersonCandidates([]);
      return;
    }
    const timer = setTimeout(() => {
      setIsSearchingPerson(true);
      apiFetch<{ items: PersonResponse[] }>(
        `/api/v1/persons?q=${encodeURIComponent(personQuery)}&limit=5`
      )
        .then((res) => setPersonCandidates(res.items || []))
        .catch(() => setPersonCandidates([]))
        .finally(() => setIsSearchingPerson(false));
    }, 300);
    return () => clearTimeout(timer);
  }, [personQuery]);

  // Build category filter query param string
  const activeCategoriesParam = useMemo(() => {
    const active = Object.entries(filters.categories)
      .filter(([_, enabled]) => enabled)
      .map(([cat]) => cat);
    return active.join(',');
  }, [filters.categories]);

  // 3. Query Ego Graph
  const { data: graphData, isLoading: isLoadingGraph } = useQuery({
    queryKey: [
      'graph',
      'ego',
      centerPersonId,
      filters.depth,
      activeCategoriesParam,
      filters.minStrength,
      filters.includeEnded,
    ],
    queryFn: () => {
      const url = `/api/v1/graph/ego/${centerPersonId}?depth=${filters.depth}&categories=${encodeURIComponent(
        activeCategoriesParam
      )}&min_strength=${filters.minStrength}&include_ended=${filters.includeEnded}`;
      return apiFetch<EgoGraphResponse>(url);
    },
    enabled: !!centerPersonId,
  });

  // Dynamic canvas nodes and edges state
  const [nodes, setNodes, onNodesChange] = useNodesState<Node<PersonNodeData>>([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>([]);

  // Keep tracks of all loaded raw nodes & edges for inspector
  const [canvasNodes, setCanvasNodes] = useState<GraphNode[]>([]);
  const [canvasEdges, setCanvasEdges] = useState<GraphEdge[]>([]);

  // Expanding neighbor state
  const [isExpanding, setIsExpanding] = useState(false);

  // Radial layout builder
  const computeRadialLayout = useCallback(
    (
      centerId: string,
      rawNodes: GraphNode[],
      rawEdges: GraphEdge[],
      spotlight?: PathResponse | null
    ) => {
      const centerX = 500;
      const centerY = 400;

      const pathNodeIds = spotlight?.found
        ? new Set(spotlight.path_nodes.map((n) => n.id))
        : decisionHighlights;
      const pathEdgeKeys = spotlight?.found
        ? new Set(
            spotlight.path_edges.map(
              (e) => `${min(e.source, e.target)}:${max(e.source, e.target)}`
            )
          )
        : decisionHighlights
        ? new Set(
            rawEdges
              .filter(
                (e) =>
                  decisionHighlights.has(e.source) && decisionHighlights.has(e.target)
              )
              .map((e) => `${min(e.source, e.target)}:${max(e.source, e.target)}`)
          )
        : null;

      function min(a: string, b: string) {
        return a < b ? a : b;
      }
      function max(a: string, b: string) {
        return a > b ? a : b;
      }

      // Group nodes into rings: Center (depth 0), Ring 1 (direct neighbors), Ring 2 (outer)
      const directNeighborIds = new Set<string>();
      rawEdges.forEach((e) => {
        if (e.source === centerId) directNeighborIds.add(e.target);
        if (e.target === centerId) directNeighborIds.add(e.source);
      });

      const ring1: GraphNode[] = [];
      const ring2: GraphNode[] = [];

      rawNodes.forEach((n) => {
        if (n.id === centerId) return;
        if (directNeighborIds.has(n.id)) {
          ring1.push(n);
        } else {
          ring2.push(n);
        }
      });

      const layoutNodes: Node<PersonNodeData>[] = [];

      // Center Node
      const centerObj = rawNodes.find((n) => n.id === centerId);
      if (centerObj) {
        layoutNodes.push({
          id: centerObj.id,
          type: 'personNode',
          position: { x: centerX, y: centerY },
          data: {
            id: centerObj.id,
            label: centerObj.label,
            category: centerObj.category,
            is_ego: true,
            photo_thumb_url: centerObj.photo_thumb_url,
            occupation: centerObj.occupation,
            dimmed: pathNodeIds ? !pathNodeIds.has(centerObj.id) : false,
            highlighted: pathNodeIds ? pathNodeIds.has(centerObj.id) : false,
          },
        });
      }

      // Ring 1 (Radius 220px)
      const r1 = 220;
      const n1 = ring1.length;
      ring1.forEach((node, i) => {
        const theta = (2 * Math.PI * i) / (n1 || 1);
        const x = centerX + r1 * Math.cos(theta);
        const y = centerY + r1 * Math.sin(theta);
        layoutNodes.push({
          id: node.id,
          type: 'personNode',
          position: { x: Math.round(x), y: Math.round(y) },
          data: {
            id: node.id,
            label: node.label,
            category: node.category,
            is_ego: false,
            photo_thumb_url: node.photo_thumb_url,
            occupation: node.occupation,
            dimmed: pathNodeIds ? !pathNodeIds.has(node.id) : false,
            highlighted: pathNodeIds ? pathNodeIds.has(node.id) : false,
          },
        });
      });

      // Ring 2 (Radius 420px)
      const r2 = 420;
      const n2 = ring2.length;
      ring2.forEach((node, i) => {
        const theta = (2 * Math.PI * i) / (n2 || 1) + 0.15;
        const x = centerX + r2 * Math.cos(theta);
        const y = centerY + r2 * Math.sin(theta);
        layoutNodes.push({
          id: node.id,
          type: 'personNode',
          position: { x: Math.round(x), y: Math.round(y) },
          data: {
            id: node.id,
            label: node.label,
            category: node.category,
            is_ego: false,
            photo_thumb_url: node.photo_thumb_url,
            occupation: node.occupation,
            dimmed: pathNodeIds ? !pathNodeIds.has(node.id) : false,
            highlighted: pathNodeIds ? pathNodeIds.has(node.id) : false,
          },
        });
      });

      // Build edges
      const layoutEdges: Edge[] = rawEdges.map((e, idx) => {
        const edgeKey = `${min(e.source, e.target)}:${max(e.source, e.target)}`;
        const isPathEdge = pathEdgeKeys ? pathEdgeKeys.has(edgeKey) : false;
        const isDimmed = pathEdgeKeys ? !isPathEdge : false;

        const color = isPathEdge
          ? '#4f46e5'
          : EDGE_CATEGORY_COLORS[e.category] || '#94a3b8';

        return {
          id: `e-${e.source}-${e.target}-${idx}`,
          source: e.source,
          target: e.target,
          type: 'default',
          animated: isPathEdge,
          style: {
            stroke: color,
            strokeWidth: isPathEdge ? 4 : Math.max(1.5, e.strength),
            opacity: isDimmed ? 0.15 : 0.85,
          },
        };
      });

      setNodes(layoutNodes);
      setEdges(layoutEdges);
    },
    [setNodes, setEdges, decisionHighlights]
  );

  // Update layout when graphData or spotlight changes
  useEffect(() => {
    if (graphData) {
      setCanvasNodes(graphData.nodes);
      setCanvasEdges(graphData.edges);
      computeRadialLayout(
        graphData.center_id,
        graphData.nodes,
        graphData.edges,
        highlightedPath
      );
    }
  }, [graphData, highlightedPath, decisionHighlights, computeRadialLayout]);

  // Handle node click -> open Inspector Drawer
  const handleNodeClick = (_: React.MouseEvent, node: Node) => {
    setSelectedNodeId(node.id);
  };

  // Expand neighbors action
  const handleExpandNeighbors = async (personId: string) => {
    setIsExpanding(true);
    try {
      const currentIds = canvasNodes.map((n) => n.id).join(',');
      const res = await apiFetch<ExpandResponse>(
        `/api/v1/graph/expand/${personId}?exclude=${encodeURIComponent(currentIds)}`
      );

      if (res.nodes.length > 0) {
        const mergedNodes = [...canvasNodes, ...res.nodes];
        const mergedEdges = [...canvasEdges, ...res.edges];
        setCanvasNodes(mergedNodes);
        setCanvasEdges(mergedEdges);
        computeRadialLayout(
          centerPersonId,
          mergedNodes,
          mergedEdges,
          highlightedPath
        );
      }
    } catch {
      // expand error handled silently
    } finally {
      setIsExpanding(false);
    }
  };

  const selectedNodeObj = useMemo(() => {
    return canvasNodes.find((n) => n.id === selectedNodeId) || null;
  }, [canvasNodes, selectedNodeId]);

  return (
    <div className="relative flex flex-col h-[calc(100vh-4rem)] overflow-hidden bg-gray-50 dark:bg-gray-950">
      {/* Top Bar: Tabs & Search */}
      <div className="flex flex-wrap items-center justify-between gap-4 p-4 bg-white dark:bg-gray-900 border-b border-gray-200 dark:border-gray-800 z-10 shadow-xs">
        {/* Navigation Tabs */}
        <div className="flex items-center gap-1 bg-gray-100 dark:bg-gray-800 p-1 rounded-xl">
          <button
            onClick={() => setActiveTab('ego')}
            className={`py-1.5 px-4 rounded-lg text-xs font-semibold transition ${
              activeTab === 'ego'
                ? 'bg-white dark:bg-gray-700 text-indigo-600 dark:text-indigo-400 shadow-xs'
                : 'text-gray-600 dark:text-gray-400 hover:text-gray-900'
            }`}
          >
            🕸️ {t('graph.ego_view', 'Ego Network')}
          </button>
          <button
            onClick={() => setActiveTab('path')}
            className={`py-1.5 px-4 rounded-lg text-xs font-semibold transition ${
              activeTab === 'path'
                ? 'bg-white dark:bg-gray-700 text-indigo-600 dark:text-indigo-400 shadow-xs'
                : 'text-gray-600 dark:text-gray-400 hover:text-gray-900'
            }`}
          >
            🧭 {t('graph.path_finder', 'Path Finder')}
          </button>
          <button
            onClick={() => setActiveTab('family')}
            className={`py-1.5 px-4 rounded-lg text-xs font-semibold transition ${
              activeTab === 'family'
                ? 'bg-white dark:bg-gray-700 text-indigo-600 dark:text-indigo-400 shadow-xs'
                : 'text-gray-600 dark:text-gray-400 hover:text-gray-900'
            }`}
          >
            🌳 {t('graph.family_view', 'Family Tree')}
          </button>
        </div>

        {/* Person Selector Autocomplete (for Ego & Path) */}
        {activeTab !== 'family' && (
          <div className="relative min-w-[260px]">
            <input
              type="text"
              value={personQuery}
              onChange={(e) => setPersonQuery(e.target.value)}
              placeholder={t('graph.select_person', 'Search & select person...')}
              className="w-full text-xs p-2 rounded-lg border border-gray-300 dark:border-gray-700 bg-white dark:bg-gray-800 text-gray-900 dark:text-gray-100 focus:ring-2 focus:ring-indigo-500 shadow-xs"
            />
            {isSearchingPerson && (
              <span className="absolute right-3 top-2.5 text-xs text-gray-400">
                ...
              </span>
            )}

            {/* Candidates Dropdown */}
            {personCandidates.length > 0 && (
              <div className="absolute z-50 top-full left-0 w-full mt-1 bg-white dark:bg-gray-800 rounded-lg shadow-xl border border-gray-200 dark:border-gray-700 overflow-hidden">
                {personCandidates.map((p) => (
                  <div
                    key={p.id}
                    onClick={() => {
                      setCenterPersonId(p.id);
                      setPersonQuery('');
                      setPersonCandidates([]);
                    }}
                    className="p-2.5 text-xs hover:bg-gray-100 dark:hover:bg-gray-700 cursor-pointer flex justify-between items-center"
                  >
                    <span className="font-medium text-gray-900 dark:text-gray-100">
                      {p.full_name}
                    </span>
                    <span className="text-gray-400 text-[11px]">
                      {p.occupation || ''}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Main View Area */}
      <div className="relative flex-1 w-full h-full">
        {activeTab === 'family' ? (
          <div className="p-6 overflow-y-auto h-full max-w-5xl mx-auto">
            <FamilyTreeView />
          </div>
        ) : (
          <>
            {/* Path Finder Floating Panel (when on Path tab) */}
            {activeTab === 'path' && (
              <div className="absolute top-4 left-1/2 -translate-x-1/2 z-20 w-full max-w-2xl px-4">
                <PathFinder
                  onPathFound={(path) => {
                    setHighlightedPath(path);
                    if (path?.found && path.path_nodes.length > 0) {
                      setCenterPersonId(path.path_nodes[0].id);
                    }
                  }}
                />
              </div>
            )}

            {/* Loading Indicator */}
            {isLoadingGraph && (
              <div className="absolute top-2 left-1/2 -translate-x-1/2 z-20 bg-indigo-600/90 text-white text-xs px-4 py-1.5 rounded-full shadow-lg backdrop-blur-sm flex items-center gap-2">
                <span>🔄</span>
                <span>{t('graph.loading', 'Loading graph...')}</span>
              </div>
            )}

            {/* Truncated Nodes Warning Banner */}
            {!isLoadingGraph && graphData?.truncated && (
              <div className="absolute top-2 left-1/2 -translate-x-1/2 z-20 bg-amber-500/90 text-white text-xs px-4 py-1.5 rounded-full shadow-lg backdrop-blur-sm flex items-center gap-2">
                <span>⚠️</span>
                <span>{t('graph.truncated_warning', 'Displaying top 300 nodes')}</span>
              </div>
            )}

            {/* Floating Filter Panel */}
            <GraphFilters
              filters={filters}
              onChange={(newFilters) => setFilters(newFilters)}
              onReset={() =>
                setFilters({
                  categories: {
                    family: true,
                    social: true,
                    power: true,
                    business: true,
                    conflict: true,
                  },
                  minStrength: 1,
                  depth: 1,
                  includeEnded: false,
                })
              }
            />

            {/* React Flow Canvas */}
            <ReactFlow
              nodes={nodes}
              edges={edges}
              onNodesChange={onNodesChange}
              onEdgesChange={onEdgesChange}
              onNodeClick={handleNodeClick}
              nodeTypes={nodeTypes}
              fitView
              minZoom={0.2}
              maxZoom={2.5}
              className="bg-gray-50 dark:bg-gray-950"
            >
              <Background gap={24} size={1} color="#94a3b8" />
              <Controls className="!bg-white dark:!bg-gray-900 !border-gray-200 dark:!border-gray-800" />
              <MiniMap
                nodeColor={(n) => (n.data?.is_ego ? '#f59e0b' : '#6366f1')}
                className="!bg-white/80 dark:!bg-gray-900/80 !border-gray-200 dark:!border-gray-800"
              />
            </ReactFlow>

            {/* Slide-over Inspector Drawer */}
            <InspectorDrawer
              node={selectedNodeObj}
              edges={canvasEdges}
              allNodes={canvasNodes}
              onClose={() => setSelectedNodeId(null)}
              onSelectNode={(nid) => setSelectedNodeId(nid)}
              onSetAsCenter={(nid) => {
                setCenterPersonId(nid);
                setSelectedNodeId(null);
              }}
              onExpand={handleExpandNeighbors}
              isExpanding={isExpanding}
            />
          </>
        )}
      </div>
    </div>
  );
}
