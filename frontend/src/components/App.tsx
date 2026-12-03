import { Toolbar } from './Toolbar'
import { Canvas } from './Canvas'
import { ChatPanel } from './ChatPanel'

export function App() {
  return (
    <div className="h-screen flex flex-col bg-gray-100 font-sans">
      <Toolbar />
      <div className="flex flex-1 overflow-hidden">
        <Canvas />
        <ChatPanel />
      </div>
    </div>
  )
}
