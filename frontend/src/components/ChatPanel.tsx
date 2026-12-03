import { useState, useRef, useEffect } from 'react'
import { useWorkflowStore } from '../store/workflowStore'
import { api } from '../api/client'
import type { Evenement } from '../types/workflow'

export function ChatPanel() {
  const {
    workflowId,
    runId, setRunId,
    evenements, addEvenement,
    enCours, setEnCours,
    interrupted, setInterrupted,
    pendingToolCalls,
    resetRun,
    toWorkflow,
  } = useWorkflowStore()

  const [message, setMessage] = useState('')
  const [errValidation, setErrValidation] = useState<string[]>([])
  const bas = useRef<HTMLDivElement>(null)

  useEffect(() => {
    bas.current?.scrollIntoView({ behavior: 'smooth' })
  }, [evenements])

  const validerEtLancer = async () => {
    if (!workflowId || enCours) return
    setErrValidation([])

    // Sauvegarder d'abord
    await api.enregistrerWorkflow(workflowId, toWorkflow())

    // Valider
    const { valide, erreurs } = await api.validerWorkflow(workflowId)
    if (!valide) {
      setErrValidation(erreurs.map((e) => e.message))
      return
    }

    resetRun()
    setEnCours(true)

    const { run_id } = await api.lancerExecution(workflowId, message || 'Lance le workflow')
    setRunId(run_id)
    setMessage('')

    api.streamEvenements(
      run_id,
      (evt: Evenement) => {
        addEvenement(evt)
        if (evt.type === 'interrupt') {
          const calls = (evt.donnees.tool_calls as Array<{ nom: string; args: unknown }>) ?? []
          setInterrupted(true, calls)
          setEnCours(false)
        }
      },
      () => setEnCours(false),
    )
  }

  const decider = async (approuver: boolean) => {
    if (!runId) return
    setInterrupted(false)
    setEnCours(true)
    await api.decision(runId, approuver)
  }

  return (
    <div className="flex flex-col h-full bg-gray-50 border-l border-gray-200 w-80">
      <div className="p-3 border-b border-gray-200 bg-white">
        <h2 className="font-semibold text-sm text-gray-700">💬 Chat & Exécution</h2>
      </div>

      {/* Flux d'événements */}
      <div className="flex-1 overflow-y-auto p-3 space-y-2">
        {evenements.length === 0 && (
          <p className="text-xs text-gray-400 text-center mt-8">
            Lancez une exécution pour voir la trace ici.
          </p>
        )}
        {evenements.map((evt) => (
          <EvenementBulle key={evt.id} evt={evt} />
        ))}
        {enCours && (
          <div className="text-xs text-indigo-500 animate-pulse">⏳ En cours…</div>
        )}
        <div ref={bas} />
      </div>

      {/* Validation humaine */}
      {interrupted && (
        <div className="p-3 bg-amber-50 border-t border-amber-200">
          <p className="text-xs font-semibold text-amber-700 mb-1">
            ⚠️ Validation requise avant écriture
          </p>
          {pendingToolCalls.map((tc, i) => (
            <div key={i} className="text-xs text-gray-600 mb-1">
              <span className="font-mono font-semibold">{tc.nom}</span>
              <pre className="bg-white rounded p-1 mt-0.5 overflow-x-auto text-gray-500">
                {JSON.stringify(tc.args, null, 2)}
              </pre>
            </div>
          ))}
          <div className="flex gap-2 mt-2">
            <button
              onClick={() => decider(true)}
              className="flex-1 bg-green-600 text-white text-xs py-1.5 rounded hover:bg-green-700"
            >
              ✅ Approuver
            </button>
            <button
              onClick={() => decider(false)}
              className="flex-1 bg-red-500 text-white text-xs py-1.5 rounded hover:bg-red-600"
            >
              ❌ Refuser
            </button>
          </div>
        </div>
      )}

      {/* Erreurs de validation */}
      {errValidation.length > 0 && (
        <div className="p-3 bg-red-50 border-t border-red-200">
          {errValidation.map((e, i) => (
            <p key={i} className="text-xs text-red-600">{e}</p>
          ))}
        </div>
      )}

      {/* Zone de saisie */}
      <div className="p-3 border-t border-gray-200 bg-white flex gap-2">
        <input
          className="flex-1 text-sm border border-gray-300 rounded px-2 py-1.5
                     focus:outline-none focus:ring-1 focus:ring-indigo-400"
          placeholder="Message…"
          value={message}
          onChange={(e) => setMessage(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && validerEtLancer()}
          disabled={enCours || !workflowId}
        />
        <button
          onClick={validerEtLancer}
          disabled={enCours || !workflowId}
          className="bg-indigo-600 text-white text-sm px-3 rounded hover:bg-indigo-700
                     disabled:opacity-50 transition-colors"
        >
          ▶
        </button>
      </div>
    </div>
  )
}

function EvenementBulle({ evt }: { evt: Evenement }) {
  const styles: Record<string, string> = {
    message: 'bg-white border border-gray-200 text-gray-700',
    tool_call: 'bg-amber-50 border border-amber-200 text-amber-800',
    tool_result: 'bg-green-50 border border-green-200 text-green-800',
    interrupt: 'bg-orange-50 border border-orange-300 text-orange-700',
    fin: 'bg-indigo-50 border border-indigo-200 text-indigo-700',
    erreur: 'bg-red-50 border border-red-200 text-red-700',
  }

  const icones: Record<string, string> = {
    message: '🤖',
    tool_call: '🔧',
    tool_result: '✅',
    interrupt: '⚠️',
    fin: '🏁',
    erreur: '❌',
  }

  const cls = styles[evt.type] ?? 'bg-gray-100 text-gray-600'

  return (
    <div className={`rounded-lg p-2 text-xs ${cls}`}>
      <div className="font-semibold mb-0.5">
        {icones[evt.type] ?? '•'} {evt.type}
        <span className="ml-2 font-normal text-gray-400">{new Date(evt.ts).toLocaleTimeString()}</span>
      </div>
      <EvenementContenu evt={evt} />
    </div>
  )
}

function EvenementContenu({ evt }: { evt: Evenement }) {
  if (evt.type === 'message') {
    return <p className="whitespace-pre-wrap">{String(evt.donnees.contenu ?? '')}</p>
  }
  if (evt.type === 'tool_call') {
    const calls = evt.donnees.tool_calls as Array<{ nom: string; args: unknown }> ?? []
    return (
      <div>
        {calls.map((tc, i) => (
          <div key={i}>
            <span className="font-mono font-semibold">{tc.nom}</span>
            <pre className="text-xs overflow-x-auto">{JSON.stringify(tc.args, null, 2)}</pre>
          </div>
        ))}
      </div>
    )
  }
  if (evt.type === 'tool_result') {
    const res = evt.donnees.resultats as Array<{ outil: string; contenu: string }> ?? []
    return (
      <div>
        {res.map((r, i) => (
          <div key={i}>
            <span className="font-mono font-semibold">{r.outil}</span>
            <pre className="text-xs overflow-x-auto max-h-32">{r.contenu}</pre>
          </div>
        ))}
      </div>
    )
  }
  return <pre className="text-xs overflow-x-auto">{JSON.stringify(evt.donnees, null, 2)}</pre>
}
