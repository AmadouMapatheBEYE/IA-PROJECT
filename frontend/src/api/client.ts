import axios from 'axios'
import type { Workflow, Evenement } from '../types/workflow'

const BASE = '/api/v1'

export const api = {
  async creerWorkflow(wf: Partial<Workflow>) {
    const { data } = await axios.post(`${BASE}/workflows`, wf)
    return data as { id: string }
  },

  async chargerWorkflow(id: string) {
    const { data } = await axios.get(`${BASE}/workflows/${id}`)
    return data as Workflow
  },

  async enregistrerWorkflow(id: string, wf: Workflow) {
    await axios.put(`${BASE}/workflows/${id}`, wf)
  },

  async validerWorkflow(id: string) {
    const { data } = await axios.post(`${BASE}/workflows/${id}/validate`)
    return data as { valide: boolean; erreurs: Array<{ bloc: string | null; message: string }> }
  },

  async lancerExecution(id: string, message: string) {
    const { data } = await axios.post(`${BASE}/workflows/${id}/run`, { message })
    return data as { run_id: string }
  },

  streamEvenements(runId: string, onEvent: (evt: Evenement) => void, onDone: () => void) {
    const es = new EventSource(`${BASE}/runs/${runId}/events`)
    es.onmessage = (e) => {
      const evt: Evenement = JSON.parse(e.data)
      onEvent(evt)
      if (evt.type === 'stream_fin' || evt.type === 'fin' || evt.type === 'erreur') {
        es.close()
        onDone()
      }
    }
    es.onerror = () => { es.close(); onDone() }
    return () => es.close()
  },

  async decision(runId: string, approuver: boolean) {
    await axios.post(`${BASE}/runs/${runId}/decision`, { approuver })
  },

  async historiqueRuns(wfId: string) {
    const { data } = await axios.get(`${BASE}/workflows/${wfId}/runs`)
    return data as { runs: unknown[] }
  },
}
