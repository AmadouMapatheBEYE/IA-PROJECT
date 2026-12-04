import { ReactFlowProvider } from '@xyflow/react'
import { useStore } from '../store/workflowStore'
import { Canvas } from './Canvas'
import { ChatPanel } from './ChatPanel'
import { ConfigPanel } from './ConfigPanel'
import { Palette } from './Palette'
import { Toolbar } from './Toolbar'

export function App() {
  const erreurs = useStore((s) => s.erreurs)
  return (
    <ReactFlowProvider>
      <div className="h-screen flex flex-col bg-gray-100 font-sans">
        <Toolbar />
        {erreurs.length > 0 && (
          <ul className="bg-red-50 border-b border-red-200 px-4 py-1.5 text-xs text-red-700 max-h-24 overflow-y-auto">
            {erreurs.map((e, i) => <li key={i}>• {e.message}</li>)}
          </ul>
        )}
        <div className="flex flex-1 overflow-hidden">
          <Palette />
          <Canvas />
          <ConfigPanel />
          <ChatPanel />
        </div>
      </div>
    </ReactFlowProvider>
  )
}
