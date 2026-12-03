import { memo } from 'react'
import { Handle, Position, type NodeProps } from '@xyflow/react'
import type { BlocData } from '../types/workflow'

const COULEUR: Record<string, string> = {
  entree: 'bg-green-100 border-green-500',
  agent: 'bg-indigo-100 border-indigo-500',
  outil: 'bg-amber-100 border-amber-500',
  sortie: 'bg-red-100 border-red-500',
}

const ICONE: Record<string, string> = {
  entree: '💬',
  agent: '🤖',
  outil: '🔧',
  sortie: '📤',
}

export const BlocNode = memo(({ data, selected }: NodeProps<BlocData>) => {
  const cls = COULEUR[data.type] ?? 'bg-gray-100 border-gray-400'
  return (
    <div
      className={`rounded-lg border-2 px-4 py-3 shadow-sm min-w-[140px] cursor-pointer
        ${cls} ${selected ? 'ring-2 ring-offset-1 ring-brand-600' : ''}`}
    >
      <Handle type="target" position={Position.Left} className="!w-3 !h-3" />
      <div className="flex items-center gap-2">
        <span className="text-lg">{ICONE[data.type] ?? '📦'}</span>
        <div>
          <div className="text-xs font-semibold uppercase tracking-wide text-gray-500">
            {data.type}
          </div>
          <div className="text-sm font-medium text-gray-800 truncate max-w-[120px]">
            {data.label}
          </div>
        </div>
      </div>
      <Handle type="source" position={Position.Right} id="default" className="!w-3 !h-3" />
      <Handle
        type="source"
        position={Position.Bottom}
        id="tools"
        className="!w-3 !h-3 !bg-amber-500"
      />
    </div>
  )
})

BlocNode.displayName = 'BlocNode'
