import type { Donnees, TypeBloc } from './types/workflow'

export const BLOCS: Record<TypeBloc, { titre: string; icone: string; desc: string; couleur: string; defaut: Donnees }> = {
  input: {
    titre: 'Entrée (Chat)', icone: '💬', desc: 'Reçoit le message', couleur: 'bg-green-50 border-green-500',
    defaut: { welcome_message: 'Bonjour, comment puis-je vous aider ?' },
  },
  agent: {
    titre: 'Agent LLM', icone: '🤖', desc: 'Raisonne et choisit les outils', couleur: 'bg-indigo-50 border-indigo-500',
    defaut: {
      provider: 'ollama', model: 'qwen2.5:3b', temperature: 0,
      system_prompt: 'Tu es un assistant utile.', max_iterations: 10, memory: true,
    },
  },
  excel_tool: {
    titre: 'Tool01 — Excel', icone: '📊', desc: 'Lit et écrit des .xlsx', couleur: 'bg-emerald-50 border-emerald-600',
    defaut: { root: 'workspace/data', allow_read: true, allow_write: false, allow_calculations: false, human_review: true },
  },
  fs_tool: {
    titre: 'Tool02 — Fichiers', icone: '📁', desc: 'Liste, lit, écrit, déplace', couleur: 'bg-amber-50 border-amber-500',
    defaut: {
      root: 'workspace', extensions: ['.xlsx', '.csv', '.txt'],
      allow_write: false, allow_delete: false, human_review: true,
    },
  },
  output: {
    titre: 'Sortie', icone: '📤', desc: 'Affiche la réponse finale', couleur: 'bg-rose-50 border-rose-500',
    defaut: { format: 'markdown' },
  },
}

export const estOutil = (type?: string) => type === 'excel_tool' || type === 'fs_tool'
