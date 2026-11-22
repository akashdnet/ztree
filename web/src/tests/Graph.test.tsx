import React from 'react';
import { describe, it, expect, vi } from 'vitest';
import { screen, fireEvent, render } from '@testing-library/react';
import { ReactFlowProvider } from '@xyflow/react';
import { renderWithProviders } from './testUtils';
import { PersonNode } from '../components/graph/PersonNode';
import { GraphFilters, type GraphFilterState } from '../components/graph/GraphFilters';
import { InspectorDrawer } from '../components/graph/InspectorDrawer';
import { PathFinder } from '../components/graph/PathFinder';
import type { GraphNode, GraphEdge } from '../api/client';

describe('Graph Components', () => {
  it('renders PersonNode with ego badge and initials', () => {
    const egoNodeData = {
      id: 'p-1',
      label: 'Abdur Rahim',
      category: 'patriarch',
      is_ego: true,
      photo_thumb_url: null,
      occupation: 'Patriarch',
      dimmed: false,
    };

    render(
      <ReactFlowProvider>
        <PersonNode data={egoNodeData} selected={false} />
      </ReactFlowProvider>
    );
    expect(screen.getByText('Abdur Rahim')).toBeInTheDocument();
    expect(screen.getByText('AR')).toBeInTheDocument();
    expect(screen.getByText('★')).toBeInTheDocument();
    expect(screen.getByText('Patriarch')).toBeInTheDocument();
  });

  it('renders GraphFilters and handles toggle changes', () => {
    const initialFilters: GraphFilterState = {
      categories: {
        family: true,
        social: true,
        power: true,
        business: true,
        conflict: true,
      },
      minStrength: 2,
      depth: 1,
      includeEnded: false,
    };

    const handleChange = vi.fn();
    const handleReset = vi.fn();

    renderWithProviders(
      <GraphFilters
        filters={initialFilters}
        onChange={handleChange}
        onReset={handleReset}
      />
    );

    // Open filters panel
    const toggleButton = screen.getByRole('button', { name: /Filters|ফিল্টার/i });
    fireEvent.click(toggleButton);

    // Depth 2 button should trigger onChange
    const depth2Btn = screen.getByRole('button', { name: '2' });
    fireEvent.click(depth2Btn);
    expect(handleChange).toHaveBeenCalledWith(
      expect.objectContaining({ depth: 2 })
    );

    // Category checkbox uncheck
    const familyCheckbox = screen.getByLabelText(/Family/i);
    fireEvent.click(familyCheckbox);
    expect(handleChange).toHaveBeenCalled();
  });

  it('renders InspectorDrawer with person details and connection count', () => {
    const mockNode: GraphNode = {
      id: 'p-10',
      label: 'Tariq Rahim',
      category: 'Engineer',
      is_ego: false,
      photo_thumb_key: null,
      photo_thumb_url: null,
      occupation: 'Software Engineer',
    };

    const mockEdges: GraphEdge[] = [
      {
        source: 'p-10',
        target: 'p-1',
        weight: 1.0,
        category: 'family',
        status: 'active',
        strength: 5,
        type_code: 'father',
        label: 'Father',
        rel_id: 'r-1',
      },
    ];

    const allNodes: GraphNode[] = [
      mockNode,
      {
        id: 'p-1',
        label: 'Abdur Rahim',
        category: 'Patriarch',
        is_ego: true,
        photo_thumb_key: null,
        photo_thumb_url: null,
        occupation: 'Patriarch',
      },
    ];

    renderWithProviders(
      <InspectorDrawer
        node={mockNode}
        edges={mockEdges}
        allNodes={allNodes}
        onClose={vi.fn()}
        onSelectNode={vi.fn()}
        onSetAsCenter={vi.fn()}
        onExpand={vi.fn()}
      />
    );

    expect(screen.getByText('Tariq Rahim')).toBeInTheDocument();
    expect(screen.getByText('Software Engineer')).toBeInTheDocument();
    expect(screen.getByText(/Connections|সংযোগসমূহ/i)).toBeInTheDocument();
    expect(screen.getByText(/View Full Profile|সম্পূর্ণ প্রোফাইল দেখুন/i)).toBeInTheDocument();
  });

  it('renders PathFinder form with mode switches', () => {
    renderWithProviders(<PathFinder onPathFound={vi.fn()} />);

    expect(screen.getByText(/Source Person|প্রারম্ভিক ব্যক্তি/i)).toBeInTheDocument();
    expect(screen.getByText(/Target Person|গন্তব্য ব্যক্তি/i)).toBeInTheDocument();
    expect(screen.getByText(/Shortest|সংক্ষিপ্ততম/i)).toBeInTheDocument();
    expect(screen.getByText(/Strongest|শক্তিশালী/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Find.*Path|সংযোগ পথ/i })).toBeInTheDocument();
  });
});
