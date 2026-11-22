import React from 'react';
import { Handle, Position } from '@xyflow/react';

export interface PersonNodeData extends Record<string, unknown> {
  id: string;
  label: string;
  category: string | null;
  is_ego: boolean;
  photo_thumb_url: string | null;
  occupation: string | null;
  dimmed?: boolean;
  highlighted?: boolean;
}

interface PersonNodeComponentProps {
  data: PersonNodeData;
  selected?: boolean;
}

export function PersonNode({ data, selected }: PersonNodeComponentProps): React.ReactElement {
  const isEgo = data.is_ego;
  const isDimmed = data.dimmed;
  const isHighlighted = data.highlighted;

  const getInitials = (name: string): string => {
    if (!name) return '?';
    const parts = name.trim().split(/\s+/);
    if (parts.length >= 2) {
      return (parts[0][0] + parts[1][0]).toUpperCase();
    }
    return name.slice(0, 2).toUpperCase();
  };

  return (
    <div
      className={`relative flex flex-col items-center transition-all duration-300 ${
        isDimmed ? 'opacity-20 scale-90' : 'opacity-100 scale-100'
      }`}
    >
      <Handle
        type="target"
        position={Position.Top}
        className="!w-2 !h-2 !bg-gray-400 dark:!bg-gray-600 !border-none"
      />
      <Handle
        type="source"
        position={Position.Bottom}
        className="!w-2 !h-2 !bg-gray-400 dark:!bg-gray-600 !border-none"
      />

      {/* Main Avatar Bubble */}
      <div
        className={`relative flex items-center justify-center rounded-full shadow-md cursor-pointer transition-transform duration-200 hover:scale-110 ${
          isEgo
            ? 'w-16 h-16 bg-gradient-to-tr from-amber-500 to-yellow-300 text-white border-4 border-amber-300 ring-4 ring-amber-400/30'
            : isHighlighted
            ? 'w-14 h-14 bg-indigo-600 text-white border-4 border-indigo-300 ring-4 ring-indigo-400/40'
            : selected
            ? 'w-12 h-12 bg-blue-600 text-white border-2 border-blue-400 ring-2 ring-blue-500/50'
            : 'w-12 h-12 bg-white dark:bg-gray-800 text-gray-800 dark:text-gray-100 border-2 border-gray-300 dark:border-gray-600'
        }`}
      >
        {data.photo_thumb_url ? (
          <img
            src={data.photo_thumb_url}
            alt={data.label}
            className="w-full h-full object-cover rounded-full"
          />
        ) : (
          <span className={`font-bold ${isEgo ? 'text-lg' : 'text-sm'}`}>
            {getInitials(data.label)}
          </span>
        )}

        {/* Ego Crown Badge */}
        {isEgo && (
          <span
            title="Ego Node"
            className="absolute -top-2 -right-1 bg-amber-500 text-white text-[10px] font-black px-1.5 py-0.5 rounded-full shadow border border-white"
          >
            ★
          </span>
        )}
      </div>

      {/* Node Label */}
      <div className="mt-1 text-center max-w-[120px]">
        <p className="text-xs font-semibold text-gray-900 dark:text-gray-100 truncate px-1 rounded bg-white/80 dark:bg-gray-900/80 backdrop-blur-sm shadow-sm">
          {data.label}
        </p>
        {data.occupation && (
          <p className="text-[10px] text-gray-500 dark:text-gray-400 truncate">
            {data.occupation}
          </p>
        )}
      </div>
    </div>
  );
}
