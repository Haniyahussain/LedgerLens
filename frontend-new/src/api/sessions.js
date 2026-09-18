import api from "@/api/axios"

export async function getSessions() {
  const res = await api.get("/sessions")
  return res.data
}

export async function createSession() {
  const res = await api.post("/sessions")
  return res.data
}

export async function deleteSession(sessionId) {
  await api.delete(`/sessions/${sessionId}`)
}