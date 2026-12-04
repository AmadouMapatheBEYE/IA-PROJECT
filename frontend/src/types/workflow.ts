export type TypeBloc = 'input' | 'agent' | 'excel_tool' | 'fs_tool' | 'output'

export type Donnees = Record<string, unknown>

/** Le contrat JSON : les nodes et edges de React Flow. */
export interface Workflow {
  id: string
  name: string
  nodes: Array<{ id: string; type: TypeBloc; position: { x: number; y: number }; data: Donnees }>
  edges: Array<{ id: string; source: string; target: string; sourceHandle?: string | null; targetHandle?: string | null }>
}

export interface Evenement {
  id: number
  type: 'node_start' | 'tool_call' | 'tool_result' | 'interrupt' | 'decision' | 'message' | 'error' | 'end'
  data: Donnees
  ts: string
}

export interface ErreurValidation {
  node: string | null
  message: string
}

export type Statut = 'running' | 'waiting' | 'done' | 'error' | 'cancelled'

export interface ResumeRun {
  run_id: string
  message: string
  status: Statut
  created_at: string
}
