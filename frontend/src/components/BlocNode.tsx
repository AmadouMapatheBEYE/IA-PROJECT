import { memo } from 'react'
import { Handle, Position, type NodeProps } from '@xyflow/react'
import { BLOCS, estOutil } from '../blocs'
import { useStore, type Bloc } from '../store/workflowStore'

function resume(type: string, d: Record<string, unknown>): string {
  if (type === 'agent') return String(d.model || 'aucun modèle')
  if (estOutil(type)) return `${d.root || '?'}${d.allow_write ? ' · écriture' : ' · lecture'}`
  if (type === 'output') return String(d.format ?? 'markdown')
  return 'message utilisateur'
}

export const BlocNode = memo(({ id, type, data, selected }: NodeProps<Bloc>) => {
  const bloc = BLOCS[type]
  const actif = useStore((s) => s.blocActif === id)
  const enAttente = useStore((s) => s.statut === 'waiting')
  const enErreur = useStore((s) => s.erreurs.some((e) => e.node === id))

  return (
    <div
      className={`relative rounded-lg border-2 px-3 py-2 w-48 shadow-sm ${bloc.couleur}
        ${selected ? 'ring-2 ring-offset-1 ring-brand-600' : ''}
        ${enErreur ? '!border-red-600 outline outline-2 outline-red-400' : ''}
        ${actif ? `ring-4 ${enAttente ? 'ring-orange-400' : 'ring-sky-400 animate-pulse'}` : ''}`}
    >
      {type === 'agent' && <Handle type="target" position={Position.Left} className="!w-3 !h-3" />}
      {type === 'output' && <Handle type="target" position={Position.Left} className="!w-3 !h-3" />}
      {(type === 'input' || type === 'agent') && <Handle type="source" position={Position.Right} className="!w-3 !h-3" />}
      {estOutil(type) && <Handle type="source" position={Position.Top} className="!w-3 !h-3 !bg-amber-500" />}

      <div className="flex items-center gap-2">
        <span className="text-lg">{bloc.icone}</span>
        <div className="min-w-0">
          <div className="text-sm font-semibold text-gray-800 truncate">{String(data.label || bloc.titre)}</div>
          <div className="text-[11px] text-gray-500 truncate">{resume(type, data)}</div>
        </div>
      </div>

      {type === 'agent' && (
        <>
          <div className="text-[10px] text-center text-amber-700 mt-1 -mb-1">outils</div>
          <Handle id="tools" type="target" position={Position.Bottom} className="!w-4 !h-3 !rounded-sm !bg-amber-500" />
        </>
      )}
    </div>
  )
})

BlocNode.displayName = 'BlocNode'
