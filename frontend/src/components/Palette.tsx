import { BLOCS } from '../blocs'
import type { TypeBloc } from '../types/workflow'

export function Palette() {
  return (
    <aside className="w-48 shrink-0 bg-white border-r border-gray-200 p-3 flex flex-col gap-2 overflow-y-auto">
      <h2 className="text-xs font-bold uppercase tracking-widest text-gray-400 mb-1">Blocs</h2>
      {(Object.keys(BLOCS) as TypeBloc[]).map((type) => (
        <div
          key={type}
          draggable
          onDragStart={(e) => e.dataTransfer.setData('application/agentflow', type)}
          className={`rounded-lg border-l-4 border p-2 cursor-grab active:cursor-grabbing select-none ${BLOCS[type].couleur}`}
        >
          <div className="text-sm font-semibold text-gray-700">{BLOCS[type].icone} {BLOCS[type].titre}</div>
          <div className="text-xs text-gray-500">{BLOCS[type].desc}</div>
        </div>
      ))}
    </aside>
  )
}
