import { Background, Controls, MiniMap, ReactFlow, useReactFlow, type NodeTypes } from '@xyflow/react'
import '@xyflow/react/dist/style.css'

import { useStore } from '../store/workflowStore'
import type { TypeBloc } from '../types/workflow'
import { BlocNode } from './BlocNode'

const NODE_TYPES: NodeTypes = { input: BlocNode, agent: BlocNode, excel_tool: BlocNode, fs_tool: BlocNode, output: BlocNode }

export function Canvas() {
  const { nodes, edges, onNodesChange, onEdgesChange, onConnect, connexionValide, ajouterBloc } = useStore()
  const statut = useStore((s) => s.statut)
  const { screenToFlowPosition } = useReactFlow()

  const deposer = (e: React.DragEvent) => {
    e.preventDefault()
    const type = e.dataTransfer.getData('application/agentflow') as TypeBloc
    if (type) ajouterBloc(type, screenToFlowPosition({ x: e.clientX, y: e.clientY }))
  }

  return (
    <div className="flex-1 relative min-w-0" onDrop={deposer} onDragOver={(e) => e.preventDefault()}>
      <ReactFlow
        nodes={nodes}
        edges={statut === 'running' ? edges.map((e) => ({ ...e, animated: true })) : edges}
        nodeTypes={NODE_TYPES}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        onConnect={onConnect}
        isValidConnection={connexionValide}
        deleteKeyCode={['Delete', 'Backspace']}
        fitView
        fitViewOptions={{ maxZoom: 1, padding: 0.15 }}
      >
        <Background gap={16} size={1} />
        <Controls />
        <MiniMap nodeStrokeWidth={3} zoomable pannable className="!hidden xl:!block" />
      </ReactFlow>
      {nodes.length === 0 && (
        <div className="absolute inset-0 flex items-center justify-center pointer-events-none text-sm text-gray-400 text-center px-6">
          Glissez des blocs depuis la palette, ou cliquez sur « Scénario démo ».
        </div>
      )}
    </div>
  )
}
