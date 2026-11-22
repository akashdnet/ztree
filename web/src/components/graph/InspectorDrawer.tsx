import React from 'react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';
import type { GraphEdge, GraphNode } from '../../api/client';

interface InspectorDrawerProps {
  node: GraphNode | null;
  edges: GraphEdge[];
  allNodes: GraphNode[];
  onClose: () => void;
  onSelectNode: (nodeId: string) => void;
  onSetAsCenter: (nodeId: string) => void;
  onExpand: (nodeId: string) => void;
  isExpanding?: boolean;
}

export function InspectorDrawer({
  node,
  edges,
  allNodes,
  onClose,
  onSelectNode,
  onSetAsCenter,
  onExpand,
  isExpanding = false,
}: InspectorDrawerProps): React.ReactElement | null {
  const { t } = useTranslation();

  if (!node) return null;

  // Filter edges connected to this node
  const connectedEdges = edges.filter(
    (e) => e.source === node.id || e.target === node.id
  );

  const getNeighbor = (edge: GraphEdge): GraphNode | undefined => {
    const neighborId = edge.source === node.id ? edge.target : edge.source;
    return allNodes.find((n) => n.id === neighborId);
  };

  const getCategoryColor = (cat: string): string => {
    switch (cat) {
      case 'family':
        return 'bg-purple-100 text-purple-800 dark:bg-purple-900/40 dark:text-purple-300 border-purple-300';
      case 'social':
        return 'bg-blue-100 text-blue-800 dark:bg-blue-900/40 dark:text-blue-300 border-blue-300';
      case 'power':
        return 'bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300 border-amber-300';
      case 'business':
        return 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-300 border-emerald-300';
      case 'conflict':
        return 'bg-red-100 text-red-800 dark:bg-red-900/40 dark:text-red-300 border-red-300';
      default:
        return 'bg-gray-100 text-gray-800 dark:bg-gray-800 dark:text-gray-300 border-gray-300';
    }
  };

  return (
    <div className="absolute top-0 right-0 h-full w-80 md:w-96 bg-white/95 dark:bg-gray-900/95 backdrop-blur-md shadow-2xl border-l border-gray-200 dark:border-gray-800 z-30 flex flex-col transition-all duration-300">
      {/* Header */}
      <div className="flex items-center justify-between px-5 py-4 border-b border-gray-200 dark:border-gray-800">
        <h3 className="font-bold text-gray-900 dark:text-gray-100">
          {t('graph.inspector', 'Person Details')}
        </h3>
        <button
          onClick={onClose}
          className="text-gray-400 hover:text-gray-600 dark:hover:text-gray-200 p-1.5 rounded-lg hover:bg-gray-100 dark:hover:bg-gray-800 transition"
        >
          ✕
        </button>
      </div>

      {/* Body */}
      <div className="flex-1 overflow-y-auto p-5 space-y-6">
        {/* Person Card */}
        <div className="flex items-center gap-4">
          <div className="w-16 h-16 rounded-full bg-indigo-100 dark:bg-indigo-900/50 text-indigo-700 dark:text-indigo-300 flex items-center justify-center font-bold text-xl border-2 border-indigo-200 dark:border-indigo-700 overflow-hidden">
            {node.photo_thumb_url ? (
              <img
                src={node.photo_thumb_url}
                alt={node.label}
                className="w-full h-full object-cover"
              />
            ) : (
              node.label.slice(0, 2).toUpperCase()
            )}
          </div>
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-1.5">
              <h4 className="font-bold text-lg text-gray-900 dark:text-gray-100 truncate">
                {node.label}
              </h4>
              {node.is_ego && (
                <span className="text-[10px] font-bold bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300 px-1.5 py-0.5 rounded border border-amber-300">
                  Ego
                </span>
              )}
            </div>
            {node.occupation && (
              <p className="text-xs text-gray-500 dark:text-gray-400 truncate">
                {node.occupation}
              </p>
            )}
            <p className="text-[11px] text-gray-400 font-mono mt-0.5 truncate">
              ID: {node.id.slice(0, 8)}...
            </p>
          </div>
        </div>

        {/* Action Buttons */}
        <div className="flex flex-col gap-2 pt-2">
          <Link
            to={`/persons/${node.id}`}
            className="w-full py-2 px-3 text-center bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg text-sm font-medium transition shadow-sm"
          >
            {t('graph.view_profile', 'View Full Profile')}
          </Link>
          <div className="flex gap-2">
            <button
              onClick={() => onSetAsCenter(node.id)}
              className="flex-1 py-1.5 px-3 bg-gray-100 hover:bg-gray-200 dark:bg-gray-800 dark:hover:bg-gray-700 text-gray-800 dark:text-gray-200 rounded-lg text-xs font-medium transition"
            >
              {t('graph.ego_view', 'Center Ego')}
            </button>
            <button
              onClick={() => onExpand(node.id)}
              disabled={isExpanding}
              className="flex-1 py-1.5 px-3 bg-gray-100 hover:bg-gray-200 dark:bg-gray-800 dark:hover:bg-gray-700 text-gray-800 dark:text-gray-200 rounded-lg text-xs font-medium transition disabled:opacity-50"
            >
              {isExpanding ? '...' : t('graph.expand', 'Expand')}
            </button>
          </div>
        </div>

        {/* Connections List */}
        <div>
          <h5 className="font-semibold text-xs text-gray-500 dark:text-gray-400 uppercase tracking-wider mb-3">
            {t('graph.connections', 'Connections')} ({connectedEdges.length})
          </h5>
          {connectedEdges.length === 0 ? (
            <p className="text-sm text-gray-500 dark:text-gray-400 italic">
              {t('graph.no_nodes', 'No visible connections')}
            </p>
          ) : (
            <div className="space-y-2">
              {connectedEdges.map((edge, idx) => {
                const neighbor = getNeighbor(edge);
                return (
                  <div
                    key={`${edge.source}-${edge.target}-${idx}`}
                    onClick={() => neighbor && onSelectNode(neighbor.id)}
                    className="p-2.5 rounded-lg border border-gray-200 dark:border-gray-800 hover:bg-gray-50 dark:hover:bg-gray-800/60 cursor-pointer transition flex items-center justify-between"
                  >
                    <div className="min-w-0 pr-2">
                      <p className="text-sm font-medium text-gray-900 dark:text-gray-100 truncate">
                        {neighbor?.label || 'Unknown'}
                      </p>
                      <p className="text-[11px] text-gray-500 dark:text-gray-400">
                        {edge.label || edge.type_code}
                      </p>
                    </div>
                    <div className="flex flex-col items-end gap-1">
                      <span
                        className={`text-[10px] px-2 py-0.5 rounded-full font-medium border ${getCategoryColor(
                          edge.category
                        )}`}
                      >
                        {edge.category}
                      </span>
                      <span className="text-[10px] text-gray-400">
                        Str: {edge.strength}/5
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
