import { useRef, useState } from 'react'
import { api, messageErreur, sauvegarder } from '../api/client'
import { useStore } from '../store/workflowStore'
import type { Workflow } from '../types/workflow'

export function Toolbar() {
  const { workflowId, nom, notification, notifier, charger, exporter } = useStore()
  const [liste, setListe] = useState<Array<{ id: string; name: string }> | null>(null)
  const fichier = useRef<HTMLInputElement>(null)
  const occupe = useStore((s) => s.statut === 'running')

  const essayer = (action: () => Promise<void> | void) => async () => {
    try { await action() } catch (e) { notifier(messageErreur(e)) }
  }

  const enregistrer = async () => {
    const id = await sauvegarder(exporter())
    useStore.setState({ workflowId: id })
    return id
  }

  const valider = essayer(async () => {
    const { valid, errors } = await api.valider(await enregistrer())
    useStore.setState({ erreurs: errors })
    notifier(valid ? '✅ Workflow valide' : `❌ ${errors.length} erreur(s), voir le détail sous la barre`)
  })

  const telecharger = () => {
    const url = URL.createObjectURL(new Blob([JSON.stringify(exporter(), null, 2)], { type: 'application/json' }))
    const lien = Object.assign(document.createElement('a'), { href: url, download: `${nom.replace(/[^\p{L}\p{N}]+/gu, '_')}.json` })
    lien.click()
    URL.revokeObjectURL(url)
  }

  const importer = async (f: File) => {
    const wf = JSON.parse(await f.text()) as Workflow
    if (!Array.isArray(wf.nodes) || !Array.isArray(wf.edges)) throw new Error('Ce fichier n’est pas un workflow AgentFlow')
    charger(wf, await api.creer(wf)) // le serveur valide le format avant l'affichage
    notifier('Workflow importé')
  }

  const demo = essayer(async () => {
    const wf = await api.scenario()
    const existant = (await api.lister()).some((w) => w.id === wf.id)
    if (existant) charger(await api.charger(wf.id), wf.id)
    else charger(wf, await api.creer(wf))
  })

  return (
    <header className="bg-white border-b border-gray-200 flex flex-wrap items-center px-3 py-2 gap-2">
      <span className="font-bold text-indigo-600 text-lg mr-1">⚡ AgentFlow</span>
      <input
        className="text-sm border border-gray-200 rounded px-2 py-1 w-52 focus:outline-none focus:ring-1 focus:ring-indigo-400"
        value={nom} onChange={(e) => useStore.setState({ nom: e.target.value })} aria-label="Nom du workflow"
      />
      <button disabled={occupe} onClick={() => charger({ id: '', name: 'Nouveau workflow', nodes: [], edges: [] }, null)} className={bouton}>➕ Nouveau</button>
      <button onClick={essayer(async () => { await enregistrer(); notifier('Workflow sauvegardé') })} className={bouton}>💾 Sauvegarder</button>
      <button disabled={occupe} onClick={essayer(async () => setListe(liste ? null : await api.lister()))} className={bouton}>📂 Charger</button>
      <button disabled={occupe} onClick={valider} className={bouton}>✔️ Valider</button>
      <button onClick={telecharger} className={bouton}>⬇️ Exporter</button>
      <button disabled={occupe} onClick={() => fichier.current?.click()} className={bouton}>⬆️ Importer</button>
      <button disabled={occupe} onClick={demo} className={`${bouton} !bg-amber-500 !text-white`}>🎓 Scénario démo</button>
      <input ref={fichier} type="file" accept=".json" hidden
        onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ''; if (f) essayer(() => importer(f))() }} />

      {liste && (
        <select className="text-xs border rounded p-1.5 max-w-xs" defaultValue=""
          onChange={(e) => { const id = e.target.value; setListe(null); essayer(async () => charger(await api.charger(id), id))() }}>
          <option value="" disabled>{liste.length ? 'Choisir un workflow…' : 'Aucun workflow enregistré'}</option>
          {liste.map((w) => <option key={w.id} value={w.id}>{w.name} ({w.id})</option>)}
        </select>
      )}

      <span className="ml-auto text-xs text-gray-600" role="status">{notification}</span>
      {workflowId && <span className="text-xs text-gray-400 font-mono">{workflowId}</span>}
    </header>
  )
}

const bouton = 'text-xs px-2.5 py-1.5 rounded bg-gray-100 hover:bg-gray-200 text-gray-700 disabled:opacity-50'
