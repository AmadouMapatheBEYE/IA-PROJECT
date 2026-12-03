import { useWorkflowStore } from '../store/workflowStore'
import { api } from '../api/client'

export function Toolbar() {
  const { workflowId, workflowNom, setWorkflowId, setWorkflowNom, toWorkflow, loadFromWorkflow } =
    useWorkflowStore()

  const nouveau = async () => {
    const wf = toWorkflow()
    const { id } = await api.creerWorkflow(wf)
    setWorkflowId(id)
  }

  const sauvegarder = async () => {
    if (!workflowId) {
      await nouveau()
      return
    }
    await api.enregistrerWorkflow(workflowId, toWorkflow())
    alert('Workflow sauvegardé ✓')
  }

  const charger = async () => {
    const id = prompt('ID du workflow :')
    if (!id) return
    const wf = await api.chargerWorkflow(id)
    loadFromWorkflow(wf)
  }

  const valider = async () => {
    if (!workflowId) { alert('Sauvegardez d\'abord le workflow'); return }
    await api.enregistrerWorkflow(workflowId, toWorkflow())
    const { valide, erreurs } = await api.validerWorkflow(workflowId)
    if (valide) {
      alert('✅ Workflow valide !')
    } else {
      alert('❌ Erreurs :\n' + erreurs.map((e) => `• ${e.message}`).join('\n'))
    }
  }

  const chargerScenario = async () => {
    try {
      const res = await fetch('/scenarios/notes_m2gl.json')
      const wf = await res.json()
      const { id } = await api.creerWorkflow(wf)
      wf.id = id
      loadFromWorkflow(wf)
      setWorkflowId(id)
    } catch {
      alert('Impossible de charger le scénario')
    }
  }

  return (
    <div className="h-12 bg-white border-b border-gray-200 flex items-center px-4 gap-3">
      <span className="font-bold text-indigo-600 text-lg mr-2">⚡ AgentFlow</span>

      <input
        className="text-sm border border-gray-200 rounded px-2 py-1 w-48
                   focus:outline-none focus:ring-1 focus:ring-indigo-400"
        value={workflowNom}
        onChange={(e) => setWorkflowNom(e.target.value)}
        placeholder="Nom du workflow"
      />

      <div className="flex gap-2 ml-2">
        <button onClick={sauvegarder} className={btnCls('indigo')}>💾 Sauvegarder</button>
        <button onClick={charger} className={btnCls('gray')}>📂 Charger</button>
        <button onClick={valider} className={btnCls('green')}>✔️ Valider</button>
        <button onClick={chargerScenario} className={btnCls('amber')}>🎓 Scénario démo</button>
      </div>

      {workflowId && (
        <span className="ml-auto text-xs text-gray-400 font-mono">{workflowId}</span>
      )}
    </div>
  )
}

function btnCls(color: string) {
  const map: Record<string, string> = {
    indigo: 'bg-indigo-600 hover:bg-indigo-700 text-white',
    gray: 'bg-gray-100 hover:bg-gray-200 text-gray-700',
    green: 'bg-green-600 hover:bg-green-700 text-white',
    amber: 'bg-amber-500 hover:bg-amber-600 text-white',
  }
  return `text-xs px-3 py-1.5 rounded transition-colors ${map[color] ?? map['gray']}`
}
