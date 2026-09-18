import { useEffect, useMemo, useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { AppSidebar } from "@/components/app-sidebar"
import { ChatWindowShell } from "@/components/chat/ChatWindowShell"
import {
  SidebarInset,
  SidebarProvider,
} from "@/components/ui/sidebar"
import {
  createSession,
  deleteSession,
  getSessions,
} from "@/api/sessions"

import {
  getMessages,
  sendMessage,
} from "@/api/messages"

export default function Chat() {
  const queryClient = useQueryClient()
  const [activeSessionId, setActiveSessionId] = useState(null)

  const sessionsQuery = useQuery({
    queryKey: ["sessions"],
    queryFn: getSessions,
  })

  const messagesQuery = useQuery({
  queryKey: ["messages", activeSessionId],
  queryFn: () => getMessages(activeSessionId),
  enabled: Boolean(activeSessionId),
  })

  const sessions = useMemo(
    () => sessionsQuery.data ?? [],
    [sessionsQuery.data]
  )

  useEffect(() => {
    if (activeSessionId || sessions.length === 0) {
      return
    }

    setActiveSessionId(sessions[0].id)
  }, [activeSessionId, sessions])

  useEffect(() => {
    if (!activeSessionId) {
      return
    }

    const stillExists = sessions.some((session) => session.id === activeSessionId)
    if (!stillExists && sessions.length > 0) {
      setActiveSessionId(sessions[0].id)
    }
  }, [activeSessionId, sessions])

  const createSessionMutation = useMutation({
    mutationFn: createSession,
    onSuccess: (session) => {
      queryClient.invalidateQueries({ queryKey: ["sessions"] })
      setActiveSessionId(session.id)
    },
  })

  const sendMessageMutation = useMutation({
  mutationFn: async (content) => {
    const userMessage = {
      id: `temp-${Date.now()}`,
      role: "user",
      content,
      pdf_link: null,
      created_at: new Date().toISOString(),
    }

    queryClient.setQueryData(["messages", activeSessionId], (old = []) => [
      ...old,
      userMessage,
    ])

    return sendMessage(activeSessionId, content)
  },

  onSuccess: (assistantMessage) => {
    queryClient.setQueryData(["messages", activeSessionId], (old = []) => [
      ...old,
      assistantMessage,
    ])

    queryClient.invalidateQueries({ queryKey: ["sessions"] })
  },

  onError: () => {
    queryClient.invalidateQueries({
      queryKey: ["messages", activeSessionId],
    })
  },
})

  const deleteSessionMutation = useMutation({
    mutationFn: deleteSession,
    onSuccess: (_, sessionId) => {
      queryClient.invalidateQueries({ queryKey: ["sessions"] })

      if (activeSessionId === sessionId) {
        const nextSession = sessions.find((session) => session.id !== sessionId)
        setActiveSessionId(nextSession?.id ?? null)
      }
    },
  })

  const activeSession = sessions.find(
    (session) => session.id === activeSessionId
  )

  return (
    <SidebarProvider>
      <AppSidebar
        sessions={sessions}
        activeSessionId={activeSessionId}
        isLoading={sessionsQuery.isLoading}
        isCreating={createSessionMutation.isPending}
        deletingSessionId={
          deleteSessionMutation.isPending ? deleteSessionMutation.variables : null
        }
        onCreateSession={() => createSessionMutation.mutate()}
        onSelectSession={setActiveSessionId}
        onDeleteSession={(sessionId) => deleteSessionMutation.mutate(sessionId)}
      />

      <SidebarInset className="min-h-svh overflow-hidden bg-background">
        <ChatWindowShell
          activeSession={activeSession}
          hasSessions={sessions.length > 0}
          isLoadingSessions={sessionsQuery.isLoading}
          sessionsError={sessionsQuery.error}
          isCreatingSession={createSessionMutation.isPending}
          onCreateSession={() => createSessionMutation.mutate()}
          messages={messagesQuery.data ?? []}
          isLoadingMessages={messagesQuery.isLoading}
          isSendingMessage={sendMessageMutation.isPending}
          onSendMessage={(content) => sendMessageMutation.mutate(content)}
        />
      </SidebarInset>
    </SidebarProvider>
  )
}
