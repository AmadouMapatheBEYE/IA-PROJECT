import { useState, useEffect } from 'react'
import type { Node } from '@xyflow/react'
import type { BlocData } from '../types/workflow'
import { useWorkflowStore } from '../store/workflowStore'

interface ConfigPanelProps {
  node: Node<BlocData> | null
}

export function ConfigPanel({ node }: ConfigPanelProps) {
  const updateNodeConfig = useWorkflowStore((s) => s.updateNodeConfig)
  const [raw, setRaw] = useState('')
  const [erreur, setErreur] = useState('')

  useEffect(() => {
    if (node) {
      setRaw(JSON.stringify(node.data.config, null, 2))
      setErreur('')
    }
  }, [node?.id])

  if (!node) {
    return (
      <div className="w-64 bg-white border-l border-gray-200 p-4 text-sm text-gray-400 flex items-center justify-center">
        Cliquez sur un bloc pour le configurer
      </div>
    )
  }

  const sauvegarder = () => {
    try {
      const config = JSON.parse(raw)
      updateNodeConfig(node.id, config)
      setErreur('')
    } catch {
      setErreur('JSON invalide')
    }
  }

  return (
    <div className="w-64 bg-white border-l border-gray-200 p-4 flex flex-col gap-3 overflow-y-auto">
      <h3 className="font-semibold text-gray-700 text-sm">
        ⚙️ {node.data.label}
        <span className="ml-2 text-xs text-gray-400 font-normal">({node.data.type})</span>
      </h3>

      <div>
        <label className="text-xs font-medium text-gray-500 mb-1 block">Configuration JSON</label>
        <textarea
          className="w-full text-xs font-mono border border-gray-300 rounded p-2 h-64
                     focus:outline-none focus:ring-1 focus:ring-indigo-400 resize-none"
          value={raw}
          onChange={(e) => setRaw(e.target.value)}
        />
        {erreur && <p className="text-xs text-red-500 mt-1">{erreur}</p>}
      </div>

      <button
        onClick={sauvegarder}
        className="bg-indigo-600 text-white text-sm py-1.5 rounded hover:bg-indigo-700 transition-colors"
      >
        Appliquer
      </button>

      <div className="text-xs text-gray-400 mt-2">
        <p className="font-semibold mb-1">Clés disponibles :</p>
        {node.data.type === 'agent' && (
          <pre className="bg-gray-50 p-2 rounded text-xs overflow-x-auto">{`{
  "fournisseur": "openai",
  "modele": "gpt-4o-mini",
  "temperature": 0.0,
  "systeme": "...",
  "max_iterations": 10
}`}</pre>
        )}
        {node.data.type === 'outil' && (
          <pre className="bg-gray-50 p-2 rounded text-xs overflow-x-auto">{`{
  "type_outil": "excel_tool",
  "racine": "./work",
  "human_in_the_loop": true,
  "suppression_activee": false
}`}</pre>
        )}
      </div>
    </div>
  )
}
