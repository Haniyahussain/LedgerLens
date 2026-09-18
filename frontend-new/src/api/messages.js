import api from "@/api/axios"

export async function getMessages(sessionId) {
  if (!sessionId) return []

  const res = await api.get(`/chat/${sessionId}/messages`)
  return res.data
}

export async function sendMessage(sessionId, content) {
  const res = await api.post(`/chat/${sessionId}/messages`, {
    content,
  })

  return res.data
}