import { useCallback, useRef, useState } from 'react'
import {
  ReactFlow,
  Background,
  Controls,
  MiniMap,
  type Node,
  type ReactFlowInstance,
} from '@xyflow/react'
import '@xyflow/react/dist/style.css'

import { useWorkflowStore } from '../store/workflowStore'
import { BlocNode } from './BlocNode'
import { ConfigPanel } from './ConfigPanel'
import { Palette } from './Palette'
import type { BlocData, TypeBloc } from '../types/workflow'

const NODE_TYPES = { blocNode: BlocNode }

export function Canvas() {
  const { nodes, edges, onNodesChange, onEdgesChange, onConnect, addNode } = useWorkflowStore()
  const [selectedNode, setSelectedNode] = useState<Node<BlocData> | null>(null)
  const [dragType, setDragType] = useState<TypeBloc | null>(null)
  const rfInstance = useRef<ReactFlowInstance | null>(null)
  const wrapper = useRef<HTMLDivElement>(null)

  const onDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault()
      if (!dragType || !rfInstance.current || !wrapper.current) return
      const rect = wrapper.current.getBoundingClientRect()
      const position = rfInstance.current.screenToFlowPosition({
        x: e.clientX - rect.left,
        y: e.clientY - rect.top,
      })
      addNode(dragType, position)
      setDragType(null)
    },
    [dragType, addNode],
  )

  const onNodeClick = useCallback(
    (_: React.MouseEvent, node: Node) => {
      setSelectedNode(node as Node<BlocData>)
    },
    [],
  )

  // Synchroniser la config du nœud sélectionné si elle change dans le store
  const nodesAvecSync = nodes.map((n) =>
    n.id === selectedNode?.id ? { ...n } : n,
  )

  return (
    <div className="flex flex-1 overflow-hidden">
      <Palette onDragStart={(t) => setDragType(t)} />

      <div
        ref={wrapper}
        className="flex-1 relative"
        onDrop={onDrop}
        onDragOver={(e) => e.preventDefault()}
      >
        <ReactFlow
          nodes={nodesAvecSync}
          edges={edges}
          nodeTypes={NODE_TYPES}
          onNodesChange={onNodesChange}
          onEdgesChange={onEdgesChange}
          onConnect={onConnect}
          onNodeClick={onNodeClick}
          onInit={(instance) => { rfInstance.current = instance }}
          fitView
          deleteKeyCode="Delete"
        >
          <Background gap={16} size={1} />
          <Controls />
          <MiniMap nodeStrokeWidth={3} zoomable pannable />
        </ReactFlow>
      </div>

      <ConfigPanel
        node={
          selectedNode
            ? (nodesAvecSync.find((n) => n.id === selectedNode.id) as Node<BlocData> | undefined) ?? null
            : null
        }
      />
    </div>
  )
}
