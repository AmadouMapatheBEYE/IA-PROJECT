export type TypeBloc = 'entree' | 'agent' | 'outil' | 'sortie'

export interface BlocData {
  label: string
  type: TypeBloc
  config: Record<string, unknown>
}

export interface Workflow {
  id: string
  nom: string
  blocs: Array<{
    id: string
    type: TypeBloc
    label: string
    config: Record<string, unknown>
    position: { x: number; y: number }
  }>
  aretes: Array<{
    id: string
    source: string
    target: string
  }>
}

export interface Evenement {
  id: string
  type: 'message' | 'tool_call' | 'tool_result' | 'interrupt' | 'fin' | 'erreur' | 'stream_fin'
  donnees: Record<string, unknown>
  ts: string
}
