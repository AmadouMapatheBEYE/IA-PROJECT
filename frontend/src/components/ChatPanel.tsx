import { useEffect, useRef, useState } from 'react'
import Markdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { api, messageErreur, sauvegarder, suivre } from '../api/client'
import { useStore } from '../store/workflowStore'
import type { Evenement, ResumeRun } from '../types/workflow'

const STATUTS = { running: '⏳ en cours', waiting: '⚠️ à valider', done: '✅ terminée', error: '❌ erreur', cancelled: '🚫 annulée' }

export function ChatPanel() {
  const { workflowId, nodes, runId, statut, evenements, nouvelleTrace, recevoir, exporter, notifier } = useStore()
  const [message, setMessage] = useState('')
  const [onglet, setOnglet] = useState<'chat' | 'historique'>('chat')
  const [historique, setHistorique] = useState<ResumeRun[]>([])
  const [question, setQuestion] = useState('')
  const [envoi, setEnvoi] = useState(false)
  const bas = useRef<HTMLDivElement>(null)

  const accueil = nodes.find((n) => n.type === 'input')?.data.welcome_message as string | undefined
  const format = (nodes.find((n) => n.type === 'output')?.data.format as string | undefined) ?? 'markdown'
  const occupe = envoi || statut === 'running'

  // Un seul flux ouvert, fermé quand on change d'exécution.
  useEffect(() => (runId ? suivre(runId, recevoir) : undefined), [runId, recevoir])
  useEffect(() => { bas.current?.scrollIntoView({ block: 'nearest' }) }, [evenements.length])
  useEffect(() => {
    if (onglet !== 'historique') return
    if (!workflowId) setHistorique([])
    else api.historique(workflowId).then(setHistorique).catch((e) => notifier(messageErreur(e)))
  }, [onglet, workflowId, statut, notifier])

  const lancer = async () => {
    const texte = message.trim()
    if (!texte || occupe) return
    setEnvoi(true)
    try {
      const id = await sauvegarder(exporter())
      useStore.setState({ workflowId: id })
      const { valid, errors } = await api.valider(id)
      useStore.setState({ erreurs: errors })
      if (!valid) return
      nouvelleTrace(await api.lancer(id, texte))
      setQuestion(texte)
      setMessage('')
      setOnglet('chat')
    } catch (e) {
      notifier(messageErreur(e))
    } finally {
      setEnvoi(false)
    }
  }

  const rouvrir = (run: ResumeRun) => {
    if (run.run_id !== runId) nouvelleTrace(run.run_id)
    setQuestion(run.message)
    setOnglet('chat')
  }

  const attente = statut === 'waiting' ? [...evenements].reverse().find((e) => e.type === 'interrupt') : undefined

  return (
    <aside className="flex flex-col h-full bg-gray-50 border-l border-gray-200 w-96 shrink-0">
      <div className="flex items-center bg-white border-b border-gray-200 text-sm">
        {(['chat', 'historique'] as const).map((o) => (
          <button key={o} onClick={() => setOnglet(o)}
            className={`px-4 py-2 capitalize ${onglet === o ? 'border-b-2 border-indigo-600 font-semibold' : 'text-gray-500'}`}>
            {o}
          </button>
        ))}
        {statut && <span className="ml-auto mr-3 text-xs text-gray-500">{STATUTS[statut]}</span>}
      </div>

      <div className="flex-1 overflow-y-auto p-3 space-y-2">
        {onglet === 'historique' ? (
          <>
            {historique.length === 0 && <p className="text-xs text-gray-400">Aucune exécution pour ce workflow.</p>}
            {historique.map((r) => (
              <button key={r.run_id} onClick={() => rouvrir(r)}
                className="w-full text-left bg-white border border-gray-200 rounded p-2 text-xs hover:border-indigo-400">
                <div className="flex justify-between text-gray-500">
                  <span>{new Date(r.created_at).toLocaleString('fr-FR')}</span><span>{STATUTS[r.status]}</span>
                </div>
                <div className="truncate text-gray-800">{r.message}</div>
              </button>
            ))}
          </>
        ) : (
          <>
            {accueil && <div className="rounded-lg p-2 text-xs bg-white border border-gray-200">🤖 {accueil}</div>}
            {question && runId && <div className="rounded-lg p-2 text-xs bg-indigo-600 text-white ml-8 whitespace-pre-wrap">{question}</div>}
            {evenements.map((evt) => <Bulle key={evt.id} evt={evt} format={format} />)}
            {statut === 'running' && <div className="text-xs text-indigo-500 animate-pulse">⏳ En cours…</div>}
            <div ref={bas} />
          </>
        )}
      </div>

      {attente && runId && <Validation key={attente.id} runId={runId} evt={attente} />}

      <div className="p-3 border-t border-gray-200 bg-white flex gap-2 items-end">
        <textarea rows={2} value={message} onChange={(e) => setMessage(e.target.value)} disabled={occupe}
          onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); lancer() } }}
          placeholder="Votre demande à l’agent…"
          className="flex-1 text-sm border border-gray-300 rounded px-2 py-1.5 resize-none focus:outline-none focus:ring-1 focus:ring-indigo-400" />
        <button onClick={lancer} disabled={occupe || !message.trim()} aria-label="Lancer l’agent"
          className="bg-indigo-600 text-white text-sm px-3 py-2 rounded hover:bg-indigo-700 disabled:opacity-50">▶</button>
      </div>
    </aside>
  )
}

function Validation({ runId, evt }: { runId: string; evt: Evenement }) {
  const notifier = useStore((s) => s.notifier)
  const [envoi, setEnvoi] = useState(false)
  const actions = evt.data.actions as Array<{ name: string; args: unknown }>

  const decider = async (approuver: boolean) => {
    setEnvoi(true)
    try { await api.decider(runId, approuver) } catch (e) { notifier(messageErreur(e)); setEnvoi(false) }
  }

  return (
    <div className="p-3 bg-amber-50 border-t border-amber-300 max-h-[45%] flex flex-col">
      <p className="text-xs font-semibold text-amber-800 mb-1">⚠️ Validation requise avant écriture</p>
      <div className="overflow-y-auto">
        {actions.map((a, i) => <Appel key={i} nom={a.name} args={a.args} />)}
      </div>
      <div className="flex gap-2 mt-2">
        <button disabled={envoi} onClick={() => decider(true)} className="flex-1 bg-green-600 text-white text-xs py-1.5 rounded disabled:opacity-50">✅ Approuver</button>
        <button disabled={envoi} onClick={() => decider(false)} className="flex-1 bg-red-600 text-white text-xs py-1.5 rounded disabled:opacity-50">❌ Refuser</button>
      </div>
    </div>
  )
}

function Appel({ nom, args }: { nom: string; args: unknown }) {
  return (
    <div className="mb-1">
      <span className="font-mono font-semibold text-xs">{nom}</span>
      <pre className="bg-white/70 rounded p-1 text-[11px] overflow-auto max-h-40">{JSON.stringify(args, null, 2)}</pre>
    </div>
  )
}

function Bulle({ evt, format }: { evt: Evenement; format: string }) {
  const d = evt.data
  const cadre = 'rounded-lg p-2 text-xs border'
  switch (evt.type) {
    case 'message': {
      const texte = String(d.content)
      return (
        <div className={`${cadre} bg-white border-gray-200 text-gray-800`}>
          {format === 'markdown'
            ? <div className="markdown overflow-x-auto"><Markdown remarkPlugins={[remarkGfm]}>{texte}</Markdown></div>
            : <p className="whitespace-pre-wrap">{texte}</p>}
        </div>
      )
    }
    case 'tool_call':
      return <div className={`${cadre} bg-amber-50 border-amber-200`}>🔧 Appel <Appel nom={String(d.name)} args={d.args} /></div>
    case 'tool_result':
      return (
        <div className={`${cadre} bg-green-50 border-green-200`}>
          ↩️ <span className="font-mono font-semibold">{String(d.name)}</span>
          {d.duration_ms !== undefined && <span className="text-gray-400 ml-2">{String(d.duration_ms)} ms</span>}
          <pre className="text-[11px] overflow-auto max-h-32 whitespace-pre-wrap">{String(d.result)}</pre>
        </div>
      )
    case 'interrupt':
      return <div className={`${cadre} bg-orange-50 border-orange-300`}>⚠️ L’agent attend votre validation.</div>
    case 'decision':
      return <div className={`${cadre} bg-gray-100 border-gray-200`}>{d.approve ? '✅ Action approuvée' : '❌ Action refusée'}</div>
    case 'error':
      return <div className={`${cadre} bg-red-50 border-red-300 text-red-700 whitespace-pre-wrap`}>❌ {String(d.message)}</div>
    case 'end':
      return <div className="text-xs text-center text-gray-400">🏁 {STATUTS[d.status as keyof typeof STATUTS]}</div>
    default:
      return null // node_start : visible sur le canevas
  }
}
