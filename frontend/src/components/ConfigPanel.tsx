import { BLOCS } from '../blocs'
import { useStore } from '../store/workflowStore'
import type { TypeBloc } from '../types/workflow'

type Champ =
  | { cle: string; titre: string; genre: 'texte' | 'long' | 'booleen' | 'liste' }
  | { cle: string; titre: string; genre: 'nombre'; min: number; max: number; pas: number }
  | { cle: string; titre: string; genre: 'choix'; options: string[] }

const CHAMPS: Record<TypeBloc, Champ[]> = {
  input: [{ cle: 'welcome_message', titre: 'Message d’accueil', genre: 'long' }],
  agent: [
    { cle: 'provider', titre: 'Fournisseur', genre: 'choix', options: ['ollama', 'google', 'groq', 'openai'] },
    { cle: 'model', titre: 'Modèle', genre: 'texte' },
    { cle: 'system_prompt', titre: 'Prompt système', genre: 'long' },
    { cle: 'temperature', titre: 'Température', genre: 'nombre', min: 0, max: 2, pas: 0.1 },
    { cle: 'max_iterations', titre: 'Itérations maximales', genre: 'nombre', min: 1, max: 50, pas: 1 },
    { cle: 'memory', titre: 'Mémoire', genre: 'booleen' },
  ],
  excel_tool: [
    { cle: 'root', titre: 'Dossier racine (dans workspace/)', genre: 'texte' },
    { cle: 'allow_read', titre: 'Autoriser la lecture', genre: 'booleen' },
    { cle: 'allow_write', titre: 'Autoriser l’écriture', genre: 'booleen' },
    { cle: 'allow_calculations', titre: 'Calculs de notes en Python', genre: 'booleen' },
    { cle: 'human_review', titre: 'Validation humaine avant écriture', genre: 'booleen' },
  ],
  fs_tool: [
    { cle: 'root', titre: 'Dossier racine (dans workspace/)', genre: 'texte' },
    { cle: 'extensions', titre: 'Extensions autorisées (séparées par des virgules)', genre: 'liste' },
    { cle: 'allow_write', titre: 'Autoriser l’écriture', genre: 'booleen' },
    { cle: 'allow_delete', titre: 'Autoriser la suppression', genre: 'booleen' },
    { cle: 'human_review', titre: 'Validation humaine avant écriture', genre: 'booleen' },
  ],
  output: [{ cle: 'format', titre: 'Format', genre: 'choix', options: ['markdown', 'text'] }],
}

const saisie = 'w-full text-xs border border-gray-300 rounded p-1.5 focus:outline-none focus:ring-1 focus:ring-indigo-400'

export function ConfigPanel() {
  const bloc = useStore((s) => s.nodes.find((n) => n.selected))
  const erreurs = useStore((s) => s.erreurs)
  const modifier = useStore((s) => s.modifierBloc)
  if (!bloc?.type) return null

  const valeurs = { ...BLOCS[bloc.type].defaut, ...bloc.data }
  const changer = (cle: string, valeur: unknown) => modifier(bloc.id, { [cle]: valeur })

  return (
    <aside className="w-64 shrink-0 bg-white border-l border-gray-200 p-3 flex flex-col gap-3 overflow-y-auto">
      <h3 className="font-semibold text-gray-700 text-sm">⚙️ {BLOCS[bloc.type].titre}</h3>
      {erreurs.filter((e) => e.node === bloc.id).map((e, i) => (
        <p key={i} className="text-xs text-red-600 bg-red-50 rounded p-1.5">{e.message}</p>
      ))}
      {CHAMPS[bloc.type].map((champ) => {
        const v = valeurs[champ.cle]
        const cle = `${bloc.id}-${champ.cle}`
        if (champ.genre === 'booleen') {
          return (
            <label key={cle} className="flex items-center gap-2 text-xs text-gray-700">
              <input type="checkbox" checked={Boolean(v)} onChange={(e) => changer(champ.cle, e.target.checked)} />
              {champ.titre}
            </label>
          )
        }
        return (
          <label key={cle} className="block">
            <span className="text-xs font-medium text-gray-500 mb-1 block">{champ.titre}</span>
            {champ.genre === 'long' && (
              <textarea className={`${saisie} h-40`} value={String(v ?? '')} onChange={(e) => changer(champ.cle, e.target.value)} />
            )}
            {champ.genre === 'texte' && (
              <input className={saisie} value={String(v ?? '')} onChange={(e) => changer(champ.cle, e.target.value)} />
            )}
            {champ.genre === 'nombre' && (
              <input type="number" className={saisie} min={champ.min} max={champ.max} step={champ.pas}
                value={Number(v)} onChange={(e) => changer(champ.cle, Number(e.target.value))} />
            )}
            {champ.genre === 'choix' && (
              <select className={saisie} value={String(v)} onChange={(e) => changer(champ.cle, e.target.value)}>
                {champ.options.map((o) => <option key={o}>{o}</option>)}
              </select>
            )}
            {champ.genre === 'liste' && (
              <input className={saisie} defaultValue={(v as string[]).join(', ')}
                onBlur={(e) => changer(champ.cle, e.target.value.split(',').map((x) => x.trim()).filter(Boolean))} />
            )}
          </label>
        )
      })}
    </aside>
  )
}
