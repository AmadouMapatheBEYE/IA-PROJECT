import { create } from 'zustand'
import {
  addEdge, applyEdgeChanges, applyNodeChanges,
  type Connection, type Edge, type EdgeChange, type Node, type NodeChange,
} from '@xyflow/react'
import { BLOCS, estOutil } from '../blocs'
import type { Donnees, ErreurValidation, Evenement, Statut, TypeBloc, Workflow } from '../types/workflow'

export type Bloc = Node<Donnees, TypeBloc>

interface Etat {
  nodes: Bloc[]
  edges: Edge[]
  workflowId: string | null
  nom: string
  erreurs: ErreurValidation[]
  notification: string

  runId: string | null
  statut: Statut | null
  evenements: Evenement[]
  blocActif: string | null

  onNodesChange: (changes: NodeChange<Bloc>[]) => void
  onEdgesChange: (changes: EdgeChange[]) => void
  onConnect: (c: Connection) => void
  connexionValide: (c: Connection | Edge) => boolean
  ajouterBloc: (type: TypeBloc, position: { x: number; y: number }) => void
  modifierBloc: (id: string, data: Donnees) => void
  charger: (wf: Workflow, id: string | null) => void
  exporter: () => Workflow
  notifier: (message: string) => void

  nouvelleTrace: (runId: string | null) => void
  recevoir: (evt: Evenement) => void
}

const traceVide = { runId: null, statut: null, evenements: [], blocActif: null }

export const useStore = create<Etat>((set, get) => ({
  nodes: [],
  edges: [],
  workflowId: null,
  nom: 'Nouveau workflow',
  erreurs: [],
  notification: '',
  ...traceVide,

  onNodesChange: (changes) => set((s) => ({ nodes: applyNodeChanges(changes, s.nodes) })),
  onEdgesChange: (changes) => set((s) => ({ edges: applyEdgeChanges(changes, s.edges) })),
  onConnect: (c) => set((s) => ({ edges: addEdge(c, s.edges) })),

  connexionValide: (c) => {
    const type = (id: string) => get().nodes.find((n) => n.id === id)?.type
    const source = type(c.source)
    const cible = type(c.target)
    if (c.targetHandle === 'tools') return estOutil(source) && cible === 'agent'
    return (source === 'input' && cible === 'agent') || (source === 'agent' && cible === 'output')
  },

  ajouterBloc: (type, position) => {
    if (get().nodes.some((n) => n.type === type)) {
      get().notifier(`Un seul bloc « ${BLOCS[type].titre} » par workflow.`)
      return
    }
    const id = `${type}-${Date.now().toString(36)}`
    set((s) => ({ nodes: [...s.nodes, { id, type, position, data: structuredClone(BLOCS[type].defaut) }] }))
  },

  modifierBloc: (id, data) =>
    set((s) => ({
      nodes: s.nodes.map((n) => (n.id === id ? { ...n, data: { ...n.data, ...data } } : n)),
      erreurs: s.erreurs.filter((e) => e.node !== id),
    })),

  charger: (wf, id) =>
    set({
      nodes: wf.nodes.map((n) => ({ id: n.id, type: n.type, position: n.position, data: n.data })),
      edges: wf.edges.map((e, i) => ({ ...e, id: e.id ?? `e${i}` })),
      workflowId: id,
      nom: wf.name,
      erreurs: [],
      ...traceVide,
    }),

  exporter: () => {
    const { nodes, edges, workflowId, nom } = get()
    return {
      id: workflowId ?? '',
      name: nom,
      nodes: nodes.map((n) => ({ id: n.id, type: n.type!, position: n.position, data: n.data })),
      edges: edges.map(({ id, source, target, sourceHandle, targetHandle }) => ({ id, source, target, sourceHandle, targetHandle })),
    }
  },

  notifier: (message) => {
    set({ notification: message })
    setTimeout(() => set((s) => (s.notification === message ? { notification: '' } : s)), 4000)
  },

  nouvelleTrace: (runId) => set({ ...traceVide, runId, statut: runId ? 'running' : null }),

  recevoir: (evt) =>
    set((s) => {
      if (s.evenements.some((e) => e.id === evt.id)) return s // reconnexion SSE
      const suite: Partial<Etat> = { evenements: [...s.evenements, evt] }
      if (evt.type === 'node_start') suite.blocActif = evt.data.node as string
      if (evt.type === 'interrupt') {
        suite.statut = 'waiting'
        suite.blocActif = (evt.data.actions as Array<{ node: string }>)[0]?.node ?? null
      }
      if (evt.type === 'decision') suite.statut = 'running'
      if (evt.type === 'end') {
        suite.statut = evt.data.status as Statut
        suite.blocActif = null
      }
      return suite
    }),
}))
