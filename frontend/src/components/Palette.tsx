import type { TypeBloc } from '../types/workflow'

interface PaletteProps {
  onDragStart: (type: TypeBloc) => void
}

const BLOCS: Array<{ type: TypeBloc; label: string; icone: string; desc: string }> = [
  { type: 'entree', label: 'Entrée', icone: '💬', desc: 'Point de départ — reçoit le message' },
  { type: 'agent', label: 'Agent', icone: '🤖', desc: 'LLM + LangGraph ReAct' },
  { type: 'outil', label: 'Outil', icone: '🔧', desc: 'Excel ou système de fichiers' },
  { type: 'sortie', label: 'Sortie', icone: '📤', desc: 'Affiche la réponse finale' },
]

export function Palette({ onDragStart }: PaletteProps) {
  return (
    <div className="w-52 bg-white border-r border-gray-200 p-3 flex flex-col gap-2">
      <h2 className="text-xs font-bold uppercase tracking-widest text-gray-400 mb-1">Blocs</h2>
      {BLOCS.map((b) => (
        <div
          key={b.type}
          draggable
          onDragStart={() => onDragStart(b.type)}
          className="flex items-start gap-2 p-2 rounded-lg border border-gray-200 bg-gray-50
                     hover:bg-indigo-50 hover:border-indigo-300 cursor-grab active:cursor-grabbing
                     select-none transition-colors"
        >
          <span className="text-xl mt-0.5">{b.icone}</span>
          <div>
            <div className="text-sm font-semibold text-gray-700">{b.label}</div>
            <div className="text-xs text-gray-400">{b.desc}</div>
          </div>
        </div>
      ))}
    </div>
  )
}
