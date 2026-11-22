import React, { useState } from 'react';
import { useTranslation } from 'react-i18next';

export interface GraphFilterState {
  categories: {
    family: boolean;
    social: boolean;
    power: boolean;
    business: boolean;
    conflict: boolean;
  };
  minStrength: number;
  depth: number;
  includeEnded: boolean;
}

interface GraphFiltersProps {
  filters: GraphFilterState;
  onChange: (filters: GraphFilterState) => void;
  onReset: () => void;
}

export function GraphFilters({
  filters,
  onChange,
  onReset,
}: GraphFiltersProps): React.ReactElement {
  const { t } = useTranslation();
  const [isOpen, setIsOpen] = useState(false);

  const toggleCategory = (cat: keyof GraphFilterState['categories']) => {
    onChange({
      ...filters,
      categories: {
        ...filters.categories,
        [cat]: !filters.categories[cat],
      },
    });
  };

  const handleStrengthChange = (val: number) => {
    onChange({ ...filters, minStrength: val });
  };

  const handleDepthChange = (val: number) => {
    onChange({ ...filters, depth: val });
  };

  const handleIncludeEndedChange = (checked: boolean) => {
    onChange({ ...filters, includeEnded: checked });
  };

  const categoriesConfig: Array<{
    key: keyof GraphFilterState['categories'];
    label: string;
    color: string;
  }> = [
    { key: 'family', label: 'Family', color: 'bg-purple-600' },
    { key: 'social', label: 'Social', color: 'bg-blue-500' },
    { key: 'power', label: 'Power', color: 'bg-amber-500' },
    { key: 'business', label: 'Business', color: 'bg-emerald-500' },
    { key: 'conflict', label: 'Conflict', color: 'bg-red-500' },
  ];

  return (
    <div className="absolute top-4 left-4 z-20">
      <div className="bg-white/95 dark:bg-gray-900/95 backdrop-blur-md rounded-xl shadow-lg border border-gray-200 dark:border-gray-800 transition-all duration-200 overflow-hidden w-64">
        {/* Toggle Bar */}
        <button
          onClick={() => setIsOpen(!isOpen)}
          className="w-full flex items-center justify-between px-4 py-3 text-sm font-semibold text-gray-800 dark:text-gray-200 hover:bg-gray-50 dark:hover:bg-gray-800/50 transition"
        >
          <span className="flex items-center gap-2">
            <span>⚙️</span>
            <span>{t('graph.filters', 'Filters')}</span>
          </span>
          <span className="text-xs text-gray-400">
            {isOpen ? '▲' : '▼'}
          </span>
        </button>

        {/* Collapsible Content */}
        {isOpen && (
          <div className="p-4 border-t border-gray-200 dark:border-gray-800 space-y-4 text-xs">
            {/* Depth Selector */}
            <div>
              <label className="font-semibold text-gray-700 dark:text-gray-300 block mb-1">
                {t('graph.depth', 'Depth')}: {filters.depth}
              </label>
              <div className="flex gap-2">
                {[1, 2, 3].map((d) => (
                  <button
                    key={d}
                    type="button"
                    onClick={() => handleDepthChange(d)}
                    className={`flex-1 py-1 rounded text-center font-medium transition ${
                      filters.depth === d
                        ? 'bg-indigo-600 text-white'
                        : 'bg-gray-100 dark:bg-gray-800 text-gray-700 dark:text-gray-300 hover:bg-gray-200'
                    }`}
                  >
                    {d}
                  </button>
                ))}
              </div>
            </div>

            {/* Min Strength Slider */}
            <div>
              <div className="flex justify-between items-center mb-1">
                <label className="font-semibold text-gray-700 dark:text-gray-300">
                  {t('graph.min_strength', 'Min Strength')}
                </label>
                <span className="font-bold text-indigo-600 dark:text-indigo-400">
                  {filters.minStrength}/5
                </span>
              </div>
              <input
                type="range"
                min="1"
                max="5"
                step="1"
                value={filters.minStrength}
                onChange={(e) => handleStrengthChange(Number(e.target.value))}
                className="w-full accent-indigo-600 cursor-pointer"
              />
            </div>

            {/* Categories */}
            <div>
              <label className="font-semibold text-gray-700 dark:text-gray-300 block mb-2">
                {t('graph.categories', 'Categories')}
              </label>
              <div className="space-y-1.5">
                {categoriesConfig.map((cat) => (
                  <label
                    key={cat.key}
                    className="flex items-center gap-2 cursor-pointer text-gray-700 dark:text-gray-300 hover:text-gray-900"
                  >
                    <input
                      type="checkbox"
                      checked={filters.categories[cat.key]}
                      onChange={() => toggleCategory(cat.key)}
                      className="rounded text-indigo-600 focus:ring-indigo-500 h-3.5 w-3.5"
                    />
                    <span className={`w-2.5 h-2.5 rounded-full ${cat.color}`} />
                    <span className="capitalize">{cat.label}</span>
                  </label>
                ))}
              </div>
            </div>

            {/* Include Ended Toggle */}
            <div className="pt-2 border-t border-gray-100 dark:border-gray-800">
              <label className="flex items-center justify-between cursor-pointer">
                <span className="text-gray-700 dark:text-gray-300 font-medium">
                  {t('graph.include_ended', 'Include Ended')}
                </span>
                <input
                  type="checkbox"
                  checked={filters.includeEnded}
                  onChange={(e) => handleIncludeEndedChange(e.target.checked)}
                  className="rounded text-indigo-600 focus:ring-indigo-500 h-4 w-4"
                />
              </label>
            </div>

            {/* Reset */}
            <div className="pt-2">
              <button
                type="button"
                onClick={onReset}
                className="w-full py-1 text-center text-gray-500 hover:text-gray-800 dark:hover:text-gray-200 transition font-medium"
              >
                {t('graph.reset_filters', 'Reset Filters')}
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
