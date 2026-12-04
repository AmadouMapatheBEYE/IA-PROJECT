import axios from 'axios'
import type { ErreurValidation, Evenement, ResumeRun, Workflow } from '../types/workflow'

const http = axios.create({ baseURL: '/api/v1' })

export const api = {
  scenario: async () => (await http.get<Workflow>('/scenarios/notes-m2gl')).data,
  lister: async () => (await http.get<Array<{ id: string; name: string }>>('/workflows')).data,
  charger: async (id: string) => (await http.get<Workflow>(`/workflows/${id}`)).data,
  creer: async (wf: Workflow) => (await http.post<{ id: string }>('/workflows', wf)).data.id,
  enregistrer: async (id: string, wf: Workflow) => void (await http.put(`/workflows/${id}`, wf)),
  valider: async (id: string) =>
    (await http.post<{ valid: boolean; errors: ErreurValidation[] }>(`/workflows/${id}/validate`)).data,
  lancer: async (id: string, message: string) =>
    (await http.post<{ run_id: string }>(`/workflows/${id}/runs`, { message })).data.run_id,
  historique: async (id: string) => (await http.get<ResumeRun[]>(`/workflows/${id}/runs`)).data,
  decider: async (runId: string, approve: boolean) => void (await http.post(`/runs/${runId}/decision`, { approve })),
}

/** Flux SSE d'une exécution. EventSource se reconnecte seul et reprend après le dernier id reçu. */
export function suivre(runId: string, recevoir: (evt: Evenement) => void): () => void {
  const source = new EventSource(`/api/v1/runs/${runId}/events`)
  source.onmessage = (m) => {
    const evt = JSON.parse(m.data) as Evenement
    recevoir(evt)
    if (evt.type === 'end') source.close()
  }
  return () => source.close()
}

export function messageErreur(e: unknown): string {
  if (axios.isAxiosError(e)) {
    const detail = e.response?.data?.detail
    if (typeof detail === 'string') return detail
    if (detail?.errors) return detail.errors.map((x: ErreurValidation) => x.message).join(' · ')
    if (Array.isArray(detail)) return detail.map((x) => `${x.loc?.join('.')} : ${x.msg}`).join(' · ')
    if (!e.response || e.response.status >= 500) return 'Le serveur ne répond pas : l’API est-elle lancée sur le port 8000 ?'
  }
  return e instanceof Error ? e.message : String(e)
}

/** Enregistre le canevas (en le créant au besoin) et renvoie son identifiant. */
export async function sauvegarder(wf: Workflow): Promise<string> {
  if (!wf.id) return api.creer(wf)
  await api.enregistrer(wf.id, wf)
  return wf.id
}
