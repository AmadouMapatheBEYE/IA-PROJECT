import { create } from 'zustand'
import {
  addEdge,
  applyNodeChanges,
  applyEdgeChanges,
  type Node,
  type Edge,
  type Connection,
  type NodeChange,
  type EdgeChange,
} from '@xyflow/react'
import type { BlocData, Evenement, Workflow } from '../types/workflow'

interface WorkflowState {
  // Canvas
  nodes: Node<BlocData>[]
  edges: Edge[]
  workflowId: string | null
  workflowNom: string

  // Exécution
  runId: string | null
  evenements: Evenement[]
  enCours: boolean
  interrupted: boolean
  pendingToolCalls: Array<{ nom: string; args: unknown }>

  // Actions canvas
  onNodesChange: (changes: NodeChange[]) => void
  onEdgesChange: (changes: EdgeChange[]) => void
  onConnect: (connection: Connection) => void
  addNode: (type: BlocData['type'], position: { x: number; y: number }) => void
  updateNodeConfig: (id: string, config: Record<string, unknown>) => void
  setWorkflowId: (id: string) => void
  setWorkflowNom: (nom: string) => void
  loadFromWorkflow: (wf: Workflow) => void
  toWorkflow: () => Workflow

  // Actions exécution
  setRunId: (id: string) => void
  addEvenement: (evt: Evenement) => void
  setEnCours: (v: boolean) => void
  setInterrupted: (v: boolean, calls?: Array<{ nom: string; args: unknown }>) => void
  resetRun: () => void
}

let _nodeCounter = 0
const newId = () => `node-${Date.now()}-${_nodeCounter++}`

const TYPE_COULEUR: Record<string, string> = {
  entree: '#22c55e',
  agent: '#6366f1',
  outil: '#f59e0b',
  sortie: '#ef4444',
}

export const useWorkflowStore = create<WorkflowState>((set, get) => ({
  nodes: [],
  edges: [],
  workflowId: null,
  workflowNom: 'Nouveau workflow',
  runId: null,
  evenements: [],
  enCours: false,
  interrupted: false,
  pendingToolCalls: [],

  onNodesChange: (changes) =>
    set((s) => ({ nodes: applyNodeChanges(changes, s.nodes) as Node<BlocData>[] })),

  onEdgesChange: (changes) =>
    set((s) => ({ edges: applyEdgeChanges(changes, s.edges) })),

  onConnect: (connection) =>
    set((s) => ({ edges: addEdge({ ...connection, animated: false }, s.edges) })),

  addNode: (type, position) => {
    const id = newId()
    const node: Node<BlocData> = {
      id,
      type: 'blocNode',
      position,
      data: {
        label: type.charAt(0).toUpperCase() + type.slice(1),
        type,
        config: {},
      },
      style: { border: `2px solid ${TYPE_COULEUR[type] ?? '#888'}` },
    }
    set((s) => ({ nodes: [...s.nodes, node] }))
  },

  updateNodeConfig: (id, config) =>
    set((s) => ({
      nodes: s.nodes.map((n) =>
        n.id === id ? { ...n, data: { ...n.data, config } } : n,
      ),
    })),

  setWorkflowId: (id) => set({ workflowId: id }),
  setWorkflowNom: (nom) => set({ workflowNom: nom }),

  loadFromWorkflow: (wf) => {
    const nodes: Node<BlocData>[] = wf.blocs.map((b) => ({
      id: b.id,
      type: 'blocNode',
      position: b.position,
      data: { label: b.label, type: b.type, config: b.config },
      style: { border: `2px solid ${TYPE_COULEUR[b.type] ?? '#888'}` },
    }))
    const edges: Edge[] = wf.aretes.map((a) => ({
      id: a.id,
      source: a.source,
      target: a.target,
      animated: false,
    }))
    set({ nodes, edges, workflowId: wf.id, workflowNom: wf.nom })
  },

  toWorkflow: (): Workflow => {
    const { nodes, edges, workflowId, workflowNom } = get()
    return {
      id: workflowId ?? `wf-${Date.now()}`,
      nom: workflowNom,
      blocs: nodes.map((n) => ({
        id: n.id,
        type: n.data.type,
        label: n.data.label,
        config: n.data.config,
        position: n.position,
      })),
      aretes: edges.map((e) => ({
        id: e.id,
        source: e.source,
        target: e.target,
      })),
    }
  },

  setRunId: (id) => set({ runId: id }),
  addEvenement: (evt) => set((s) => ({ evenements: [...s.evenements, evt] })),
  setEnCours: (v) => set({ enCours: v }),
  setInterrupted: (v, calls = []) =>
    set({ interrupted: v, pendingToolCalls: calls }),
  resetRun: () =>
    set({ runId: null, evenements: [], enCours: false, interrupted: false, pendingToolCalls: [] }),
}))
