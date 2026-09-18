import { useState } from "react"
import ReactMarkdown from "react-markdown"
import {
  BarChart3Icon,
  BotIcon,
  ExternalLinkIcon,
  FileTextIcon,
  LoaderCircleIcon,
  PanelTopIcon,
  SendIcon,
  SparklesIcon,
} from "lucide-react"

import { Badge } from "@/components/ui/badge"
import { Bubble, BubbleContent } from "@/components/ui/bubble"
import { Button } from "@/components/ui/button"
import {
  Message,
  MessageAvatar,
  MessageContent,
  MessageHeader,
} from "@/components/ui/message"
import {
  MessageScroller,
  MessageScrollerButton,
  MessageScrollerContent,
  MessageScrollerItem,
  MessageScrollerProvider,
  MessageScrollerViewport,
} from "@/components/ui/message-scroller"
import { Separator } from "@/components/ui/separator"
import { SidebarTrigger } from "@/components/ui/sidebar"
import { Textarea } from "@/components/ui/textarea"

function getSessionTitle(session) {
  return session?.title?.trim() || "New Chat"
}

function ChatHeader({ activeSession }) {
  return (
    <header className="flex h-14 shrink-0 items-center gap-3 border-b border-border/80 bg-background/90 px-4 backdrop-blur">
      <SidebarTrigger className="-ml-1" />
      <Separator orientation="vertical" className="h-5" />
      <div className="min-w-0 flex-1">
        <div className="flex min-w-0 items-center gap-2">
          <h1 className="truncate text-sm font-semibold">
            {activeSession ? getSessionTitle(activeSession) : "LedgerLens Chat"}
          </h1>
          <Badge
            variant="outline"
            className="hidden border-primary/30 bg-primary/10 text-primary sm:inline-flex"
          >
            NVIDIA RAG
          </Badge>
        </div>
        <p className="truncate text-xs text-muted-foreground">
          Ask questions across NVIDIA annual reports from FY2017 to FY2026.
        </p>
      </div>
    </header>
  )
}

function EmptyChatState({
  hasSessions,
  isLoadingSessions,
  sessionsError,
  isCreatingSession,
  onCreateSession,
}) {
  const title = sessionsError
    ? "Could not load sessions"
    : hasSessions
      ? "Select a session"
      : "Start a new analysis"

  const description = sessionsError
    ? "Check that your backend is running, then refresh the page."
    : hasSessions
      ? "Choose a chat from the sidebar to continue your NVIDIA report research."
      : "Create a chat session to begin asking questions about revenue, risk factors, segments, and year-over-year changes."

  return (
    <div className="flex min-h-0 flex-1 items-center justify-center p-6">
      <div className="max-w-md text-center">
        <div className="mx-auto mb-5 flex size-14 items-center justify-center rounded-xl border border-primary/30 bg-primary/10 text-primary neon-glow">
          {isLoadingSessions ? (
            <LoaderCircleIcon className="size-7 animate-spin" />
          ) : (
            <SparklesIcon className="size-7" />
          )}
        </div>

        <h2 className="text-lg font-semibold">{title}</h2>
        <p className="mt-2 text-sm leading-6 text-muted-foreground">
          {description}
        </p>

        {!hasSessions && !sessionsError && (
          <Button
            type="button"
            className="mt-6 gap-2"
            disabled={isLoadingSessions || isCreatingSession}
            onClick={onCreateSession}
          >
            {isCreatingSession ? (
              <LoaderCircleIcon className="size-4 animate-spin" />
            ) : (
              <PanelTopIcon className="size-4" />
            )}
            New Chat
          </Button>
        )}
      </div>
    </div>
  )
}

function MarkdownMessage({ content }) {
  return (
    <ReactMarkdown
      components={{
        p: ({ children }) => (
          <p className="mb-3 leading-7 last:mb-0">{children}</p>
        ),
        ul: ({ children }) => (
          <ul className="mb-3 list-disc space-y-1 pl-5 last:mb-0">
            {children}
          </ul>
        ),
        ol: ({ children }) => (
          <ol className="mb-3 list-decimal space-y-1 pl-5 last:mb-0">
            {children}
          </ol>
        ),
        li: ({ children }) => <li className="leading-7">{children}</li>,
        strong: ({ children }) => (
          <strong className="font-semibold text-foreground">{children}</strong>
        ),
        code: ({ children }) => (
          <code className="rounded bg-muted px-1.5 py-0.5 text-xs text-primary">
            {children}
          </code>
        ),
        a: ({ children, href }) => (
          <a
            href={href}
            target="_blank"
            rel="noreferrer"
            className="font-medium text-primary underline underline-offset-4 hover:text-accent"
          >
            {children}
          </a>
        ),
      }}
    >
      {content}
    </ReactMarkdown>
  )
}

function MessagesLoadingState() {
  return (
    <div className="flex min-h-0 flex-1 items-center justify-center p-6">
      <div className="flex items-center gap-2 text-sm text-muted-foreground">
        <LoaderCircleIcon className="size-4 animate-spin text-primary" />
        Loading messages...
      </div>
    </div>
  )
}

function EmptySessionMessages({ activeSession }) {
  return (
    <MessageScrollerProvider defaultScrollPosition="end">
      <MessageScroller className="flex-1">
        <MessageScrollerViewport>
          <MessageScrollerContent className="mx-auto w-full max-w-3xl px-4 py-8">
            <MessageScrollerItem>
              <Message>
                <MessageAvatar className="bg-primary/15 text-primary">
                  <BotIcon className="size-4" />
                </MessageAvatar>
                <MessageContent>
                  <MessageHeader>LedgerLens</MessageHeader>
                  <Bubble variant="outline" className="max-w-[92%]">
                    <BubbleContent className="border-primary/20 bg-card/90">
                      <p>
                        Session ready:{" "}
                        <span className="font-medium text-primary">
                          {getSessionTitle(activeSession)}
                        </span>
                      </p>
                      <p className="mt-2 text-muted-foreground">
                        Ask a question about NVIDIA revenue, margins, segments,
                        risk factors, or year-over-year changes.
                      </p>
                    </BubbleContent>
                  </Bubble>
                </MessageContent>
              </Message>
            </MessageScrollerItem>

            <div className="grid gap-3 sm:grid-cols-3">
              {[
                {
                  icon: BarChart3Icon,
                  label: "Compare revenue trends",
                },
                {
                  icon: FileTextIcon,
                  label: "Find report evidence",
                },
                {
                  icon: SparklesIcon,
                  label: "Summarize risk factors",
                },
              ].map((item) => (
                <div
                  key={item.label}
                  className="rounded-lg border border-border/80 bg-card/70 p-3 text-sm text-muted-foreground"
                >
                  <item.icon className="mb-3 size-4 text-primary" />
                  {item.label}
                </div>
              ))}
            </div>
          </MessageScrollerContent>
        </MessageScrollerViewport>
        <MessageScrollerButton className="border-primary/20 bg-card text-primary" />
      </MessageScroller>
    </MessageScrollerProvider>
  )
}

function AssistantLoadingMessage() {
  return (
    <MessageScrollerItem scrollAnchor>
      <Message>
        <MessageAvatar className="bg-primary/15 text-primary">
          <BotIcon className="size-4" />
        </MessageAvatar>

        <MessageContent>
          <Bubble variant="outline">
            <BubbleContent className="border-primary/20 bg-card/90">
              <div className="flex items-center gap-2 text-muted-foreground">
                <LoaderCircleIcon className="size-4 animate-spin text-primary" />
                LedgerLens is searching NVIDIA reports...
              </div>
            </BubbleContent>
          </Bubble>
        </MessageContent>
      </Message>
    </MessageScrollerItem>
  )
}

function MessagesList({
  activeSession,
  messages,
  isLoadingMessages,
  isSendingMessage,
}) {
  if (isLoadingMessages) {
    return <MessagesLoadingState />
  }

  if (messages.length === 0 && !isSendingMessage) {
    return <EmptySessionMessages activeSession={activeSession} />
  }

  return (
    <MessageScrollerProvider defaultScrollPosition="end">
      <MessageScroller className="flex-1">
        <MessageScrollerViewport>
          <MessageScrollerContent className="mx-auto w-full max-w-3xl px-4 py-8">
            {messages.map((message) => {
              const isUser = message.role === "user"

              return (
                <MessageScrollerItem key={message.id}>
                  <Message align={isUser ? "end" : "start"}>
                    {!isUser && (
                      <MessageAvatar className="bg-primary/15 text-primary">
                        <BotIcon className="size-4" />
                      </MessageAvatar>
                    )}

                    <MessageContent>
                      <MessageHeader>{isUser ? "You" : "LedgerLens"}</MessageHeader>

                      <Bubble
                        align={isUser ? "end" : "start"}
                        variant={isUser ? "default" : "outline"}
                        className={isUser ? "max-w-[82%]" : "max-w-[92%]"}
                      >
                        <BubbleContent
                          className={
                            isUser
                              ? "bg-primary text-primary-foreground"
                              : "border-primary/20 bg-card/90"
                          }
                        >
                          <MarkdownMessage content={message.content} />
                        </BubbleContent>
                      </Bubble>

                      {!isUser && message.pdf_link && (
                        <a
                          href={message.pdf_link}
                          target="_blank"
                          rel="noreferrer"
                          className="ml-3 mt-1 inline-flex w-fit items-center gap-2 rounded-md border border-primary/30 bg-primary/10 px-3 py-1.5 text-xs font-medium text-primary transition-colors hover:bg-primary/15 hover:text-accent"
                        >
                          <FileTextIcon className="size-3.5" />
                          Open highlighted PDF
                          <ExternalLinkIcon className="size-3" />
                        </a>
                      )}
                    </MessageContent>
                  </Message>
                </MessageScrollerItem>
              )
            })}

            {isSendingMessage && <AssistantLoadingMessage />}
          </MessageScrollerContent>
        </MessageScrollerViewport>
        <MessageScrollerButton className="border-primary/20 bg-card text-primary" />
      </MessageScroller>
    </MessageScrollerProvider>
  )
}

function MessageInput({
  activeSession,
  isSendingMessage,
  onSendMessage,
}) {
  const [draft, setDraft] = useState("")

  function handleSubmit(event) {
    event.preventDefault()

    const content = draft.trim()
    if (!content || isSendingMessage || !activeSession) {
      return
    }

    onSendMessage?.(content)
    setDraft("")
  }

  function handleKeyDown(event) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault()
      handleSubmit(event)
    }
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="shrink-0 border-t border-border/80 bg-background/95 p-4 backdrop-blur"
    >
      <div className="mx-auto flex max-w-3xl items-end gap-2 rounded-xl border border-border/80 bg-card/90 p-2 shadow-2xl">
        <Textarea
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={handleKeyDown}
          disabled={isSendingMessage || !activeSession}
          rows={1}
          placeholder="Ask about NVIDIA revenue, segments, risks, or trends..."
          className="max-h-36 min-h-10 resize-none border-0 bg-transparent shadow-none focus-visible:ring-0"
        />
        <Button
          type="submit"
          size="icon-lg"
          disabled={!draft.trim() || isSendingMessage || !activeSession}
        >
          {isSendingMessage ? (
            <LoaderCircleIcon className="size-4 animate-spin" />
          ) : (
            <SendIcon className="size-4" />
          )}
          <span className="sr-only">Send message</span>
        </Button>
      </div>
    </form>
  )
}

export function ChatWindowShell({
  activeSession,
  hasSessions,
  isLoadingSessions,
  sessionsError,
  isCreatingSession,
  onCreateSession,
  messages = [],
  isLoadingMessages = false,
  isSendingMessage = false,
  onSendMessage,
}) {
  return (
    <div className="relative flex h-svh min-w-0 flex-col overflow-hidden">
      <div className="nvidia-grid pointer-events-none absolute inset-0 opacity-60" />
      <div className="pointer-events-none absolute inset-x-0 top-0 h-36 bg-gradient-to-b from-primary/10 to-transparent" />

      <div className="relative flex min-h-0 flex-1 flex-col">
        <ChatHeader activeSession={activeSession} />

        {activeSession ? (
          <>
            <MessagesList
              activeSession={activeSession}
              messages={messages}
              isLoadingMessages={isLoadingMessages}
              isSendingMessage={isSendingMessage}
            />
            <MessageInput
              activeSession={activeSession}
              isSendingMessage={isSendingMessage}
              onSendMessage={onSendMessage}
            />
          </>
        ) : (
          <EmptyChatState
            hasSessions={hasSessions}
            isLoadingSessions={isLoadingSessions}
            sessionsError={sessionsError}
            isCreatingSession={isCreatingSession}
            onCreateSession={onCreateSession}
          />
        )}
      </div>
    </div>
  )
}
