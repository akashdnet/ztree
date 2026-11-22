import React, { useState, useEffect } from 'react';
import { useTranslation } from 'react-i18next';
import { apiFetch, type PathResponse, type PersonResponse } from '../../api/client';

interface PathFinderProps {
  onPathFound: (pathData: PathResponse | null) => void;
}

export function PathFinder({ onPathFound }: PathFinderProps): React.ReactElement {
  const { t } = useTranslation();

  // Search states for Source
  const [sourceQuery, setSourceQuery] = useState('');
  const [sourceCandidates, setSourceCandidates] = useState<PersonResponse[]>([]);
  const [selectedSource, setSelectedSource] = useState<PersonResponse | null>(null);
  const [isSearchingSource, setIsSearchingSource] = useState(false);

  // Search states for Target
  const [targetQuery, setTargetQuery] = useState('');
  const [targetCandidates, setTargetCandidates] = useState<PersonResponse[]>([]);
  const [selectedTarget, setSelectedTarget] = useState<PersonResponse | null>(null);
  const [isSearchingTarget, setIsSearchingTarget] = useState(false);

  // Path settings
  const [mode, setMode] = useState<'shortest' | 'strongest'>('shortest');
  const [includeConflict, setIncludeConflict] = useState(false);

  // Result state
  const [isLoading, setIsLoading] = useState(false);
  const [pathResult, setPathResult] = useState<PathResponse | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Debounced search for Source
  useEffect(() => {
    if (!sourceQuery.trim() || selectedSource) {
      setSourceCandidates([]);
      return;
    }
    const timer = setTimeout(() => {
      setIsSearchingSource(true);
      apiFetch<{ items: PersonResponse[] }>(
        `/api/v1/persons?q=${encodeURIComponent(sourceQuery)}&limit=5`
      )
        .then((res) => setSourceCandidates(res.items || []))
        .catch(() => setSourceCandidates([]))
        .finally(() => setIsSearchingSource(false));
    }, 300);
    return () => clearTimeout(timer);
  }, [sourceQuery, selectedSource]);

  // Debounced search for Target
  useEffect(() => {
    if (!targetQuery.trim() || selectedTarget) {
      setTargetCandidates([]);
      return;
    }
    const timer = setTimeout(() => {
      setIsSearchingTarget(true);
      apiFetch<{ items: PersonResponse[] }>(
        `/api/v1/persons?q=${encodeURIComponent(targetQuery)}&limit=5`
      )
        .then((res) => setTargetCandidates(res.items || []))
        .catch(() => setTargetCandidates([]))
        .finally(() => setIsSearchingTarget(false));
    }, 300);
    return () => clearTimeout(timer);
  }, [targetQuery, selectedTarget]);

  const handleFindPath = async () => {
    if (!selectedSource || !selectedTarget) return;

    setIsLoading(true);
    setErrorMessage(null);

    try {
      const url = `/api/v1/graph/path?from_id=${selectedSource.id}&to_id=${selectedTarget.id}&mode=${mode}&include_conflict=${includeConflict}`;
      const res = await apiFetch<PathResponse>(url);
      setPathResult(res);
      onPathFound(res);
    } catch (err: any) {
      setErrorMessage(err.message || 'Failed to calculate path');
      setPathResult(null);
      onPathFound(null);
    } finally {
      setIsLoading(false);
    }
  };

  const handleClear = () => {
    setPathResult(null);
    setErrorMessage(null);
    onPathFound(null);
  };

  return (
    <div className="bg-white/95 dark:bg-gray-900/95 backdrop-blur-md rounded-xl p-4 shadow-lg border border-gray-200 dark:border-gray-800 space-y-4">
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {/* Source Person Picker */}
        <div className="relative">
          <label className="block text-xs font-semibold text-gray-700 dark:text-gray-300 mb-1">
            {t('graph.source_person', 'Source Person')}
          </label>
          {selectedSource ? (
            <div className="flex items-center justify-between p-2 rounded-lg bg-indigo-50 dark:bg-indigo-900/30 border border-indigo-200 dark:border-indigo-800">
              <span className="text-sm font-medium text-indigo-900 dark:text-indigo-200 truncate">
                {selectedSource.full_name}
              </span>
              <button
                type="button"
                onClick={() => {
                  setSelectedSource(null);
                  setSourceQuery('');
                  handleClear();
                }}
                className="text-xs text-indigo-500 hover:text-indigo-700 ml-2"
              >
                ✕
              </button>
            </div>
          ) : (
            <div className="relative">
              <input
                type="text"
                value={sourceQuery}
                onChange={(e) => setSourceQuery(e.target.value)}
                placeholder="Search source person..."
                className="w-full text-xs p-2 rounded-lg border border-gray-300 dark:border-gray-700 bg-white dark:bg-gray-800 text-gray-900 dark:text-gray-100 focus:ring-2 focus:ring-indigo-500"
              />
              {isSearchingSource && (
                <span className="absolute right-2.5 top-2 text-xs text-gray-400">...</span>
              )}
            </div>
          )}

          {/* Source Dropdown */}
          {!selectedSource && sourceCandidates.length > 0 && (
            <div className="absolute z-40 top-full left-0 w-full mt-1 bg-white dark:bg-gray-800 rounded-lg shadow-xl border border-gray-200 dark:border-gray-700 overflow-hidden">
              {sourceCandidates.map((p) => (
                <div
                  key={p.id}
                  onClick={() => {
                    setSelectedSource(p);
                    setSourceCandidates([]);
                  }}
                  className="p-2 text-xs hover:bg-gray-100 dark:hover:bg-gray-700 cursor-pointer flex justify-between"
                >
                  <span className="font-medium text-gray-900 dark:text-gray-100">
                    {p.full_name}
                  </span>
                  <span className="text-gray-400">{p.occupation || ''}</span>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Target Person Picker */}
        <div className="relative">
          <label className="block text-xs font-semibold text-gray-700 dark:text-gray-300 mb-1">
            {t('graph.target_person', 'Target Person')}
          </label>
          {selectedTarget ? (
            <div className="flex items-center justify-between p-2 rounded-lg bg-indigo-50 dark:bg-indigo-900/30 border border-indigo-200 dark:border-indigo-800">
              <span className="text-sm font-medium text-indigo-900 dark:text-indigo-200 truncate">
                {selectedTarget.full_name}
              </span>
              <button
                type="button"
                onClick={() => {
                  setSelectedTarget(null);
                  setTargetQuery('');
                  handleClear();
                }}
                className="text-xs text-indigo-500 hover:text-indigo-700 ml-2"
              >
                ✕
              </button>
            </div>
          ) : (
            <div className="relative">
              <input
                type="text"
                value={targetQuery}
                onChange={(e) => setTargetQuery(e.target.value)}
                placeholder="Search target person..."
                className="w-full text-xs p-2 rounded-lg border border-gray-300 dark:border-gray-700 bg-white dark:bg-gray-800 text-gray-900 dark:text-gray-100 focus:ring-2 focus:ring-indigo-500"
              />
              {isSearchingTarget && (
                <span className="absolute right-2.5 top-2 text-xs text-gray-400">...</span>
              )}
            </div>
          )}

          {/* Target Dropdown */}
          {!selectedTarget && targetCandidates.length > 0 && (
            <div className="absolute z-40 top-full left-0 w-full mt-1 bg-white dark:bg-gray-800 rounded-lg shadow-xl border border-gray-200 dark:border-gray-700 overflow-hidden">
              {targetCandidates.map((p) => (
                <div
                  key={p.id}
                  onClick={() => {
                    setSelectedTarget(p);
                    setTargetCandidates([]);
                  }}
                  className="p-2 text-xs hover:bg-gray-100 dark:hover:bg-gray-700 cursor-pointer flex justify-between"
                >
                  <span className="font-medium text-gray-900 dark:text-gray-100">
                    {p.full_name}
                  </span>
                  <span className="text-gray-400">{p.occupation || ''}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Options & Action */}
      <div className="flex flex-wrap items-center justify-between gap-3 pt-1 border-t border-gray-100 dark:border-gray-800 text-xs">
        <div className="flex items-center gap-4">
          {/* Mode */}
          <div className="flex items-center gap-3">
            <label className="flex items-center gap-1 cursor-pointer">
              <input
                type="radio"
                name="pathMode"
                checked={mode === 'shortest'}
                onChange={() => setMode('shortest')}
                className="text-indigo-600 focus:ring-indigo-500"
              />
              <span className="text-gray-700 dark:text-gray-300">
                {t('graph.shortest', 'Shortest')}
              </span>
            </label>
            <label className="flex items-center gap-1 cursor-pointer">
              <input
                type="radio"
                name="pathMode"
                checked={mode === 'strongest'}
                onChange={() => setMode('strongest')}
                className="text-indigo-600 focus:ring-indigo-500"
              />
              <span className="text-gray-700 dark:text-gray-300">
                {t('graph.strongest', 'Strongest')}
              </span>
            </label>
          </div>

          {/* Include Conflict */}
          <label className="flex items-center gap-1.5 cursor-pointer ml-2">
            <input
              type="checkbox"
              checked={includeConflict}
              onChange={(e) => setIncludeConflict(e.target.checked)}
              className="rounded text-indigo-600 focus:ring-indigo-500"
            />
            <span className="text-gray-700 dark:text-gray-300">
              {t('graph.include_conflict', 'Allow Conflict')}
            </span>
          </label>
        </div>

        {/* Buttons */}
        <div className="flex items-center gap-2">
          {pathResult && (
            <button
              type="button"
              onClick={handleClear}
              className="py-1.5 px-3 rounded-lg border border-gray-300 dark:border-gray-700 text-gray-700 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-gray-800 transition"
            >
              Reset
            </button>
          )}
          <button
            type="button"
            onClick={handleFindPath}
            disabled={!selectedSource || !selectedTarget || isLoading}
            className="py-1.5 px-4 bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg font-medium transition disabled:opacity-50 shadow-sm"
          >
            {isLoading ? '...' : t('graph.find_path', 'Find Path')}
          </button>
        </div>
      </div>

      {/* Path Result Banner */}
      {errorMessage && (
        <div className="p-2.5 rounded-lg bg-red-50 dark:bg-red-900/30 text-red-700 dark:text-red-300 text-xs">
          {errorMessage}
        </div>
      )}

      {pathResult && (
        <div
          className={`p-3 rounded-lg text-xs flex items-center justify-between ${
            pathResult.found
              ? 'bg-emerald-50 dark:bg-emerald-900/30 text-emerald-800 dark:text-emerald-200 border border-emerald-200 dark:border-emerald-800'
              : 'bg-amber-50 dark:bg-amber-900/30 text-amber-800 dark:text-amber-200 border border-amber-200 dark:border-amber-800'
          }`}
        >
          {pathResult.found ? (
            <div>
              <p className="font-bold">
                ✓ {t('graph.path_found', 'Path Found')} ({pathResult.path_nodes.length - 1} hops)
              </p>
              <p className="mt-0.5 text-gray-600 dark:text-gray-300">
                {pathResult.path_nodes.map((n) => n.label).join(' ➔ ')}
              </p>
              <p className="mt-1 text-[11px] text-emerald-700 dark:text-emerald-300 font-mono">
                {t('graph.path_weight', 'Score')}: {pathResult.total_weight}
              </p>
            </div>
          ) : (
            <p>{t('graph.no_path', 'No path found between these persons.')}</p>
          )}
        </div>
      )}
    </div>
  );
}
