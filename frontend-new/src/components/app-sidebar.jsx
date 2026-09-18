import {
  BrainCircuitIcon,
  FileTextIcon,
  LoaderCircleIcon,
  MessageSquareIcon,
  PlusIcon,
  Trash2Icon,
} from "lucide-react"

import { Button } from "@/components/ui/button"
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuAction,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarMenuSkeleton,
  SidebarRail,
  useSidebar,
} from "@/components/ui/sidebar"
import { cn } from "@/lib/utils"

function formatSessionDate(value) {
  if (!value) return "Recent"

  return new Intl.DateTimeFormat("en", {
    month: "short",
    day: "numeric",
  }).format(new Date(value))
}

function getSessionTitle(session) {
  return session?.title?.trim() || "New Chat"
}

export function AppSidebar({
  sessions = [],
  activeSessionId,
  isLoading = false,
  isCreating = false,
  deletingSessionId = null,
  onCreateSession,
  onSelectSession,
  onDeleteSession,
  ...props
}) {
  const { isMobile, setOpenMobile } = useSidebar()

  const handleSelectSession = (sessionId) => {
    onSelectSession?.(sessionId)
    if (isMobile) {
      setOpenMobile(false)
    }
  }

  return (
    <Sidebar collapsible="icon" className="border-sidebar-border" {...props}>
      <SidebarHeader className="border-b border-sidebar-border/80 p-3">
        <SidebarMenu>
          <SidebarMenuItem>
            <SidebarMenuButton
              size="lg"
              className="cursor-default hover:bg-transparent active:bg-transparent"
            >
              <div className="flex size-9 items-center justify-center rounded-lg bg-primary text-primary-foreground neon-glow">
                <BrainCircuitIcon className="size-5" />
              </div>
              <div className="grid flex-1 text-left text-sm leading-tight">
                <span className="truncate font-semibold tracking-wide">
                  LEDGERLENS
                </span>
                <span className="truncate text-xs text-sidebar-foreground/65">
                  NVIDIA report RAG
                </span>
              </div>
            </SidebarMenuButton>
          </SidebarMenuItem>
        </SidebarMenu>

        <Button
          type="button"
          className="mt-2 w-full justify-start gap-2 group-data-[collapsible=icon]:justify-center group-data-[collapsible=icon]:px-0"
          disabled={isCreating}
          onClick={onCreateSession}
        >
          {isCreating ? (
            <LoaderCircleIcon className="size-4 animate-spin" />
          ) : (
            <PlusIcon className="size-4" />
          )}
          <span className="group-data-[collapsible=icon]:hidden">New Chat</span>
        </Button>
      </SidebarHeader>

      <SidebarContent>
        <SidebarGroup>
          <SidebarGroupLabel>Sessions</SidebarGroupLabel>
          <SidebarGroupContent>
            <SidebarMenu>
              {isLoading &&
                Array.from({ length: 5 }).map((_, index) => (
                  <SidebarMenuSkeleton key={index} showIcon />
                ))}

              {!isLoading && sessions.length === 0 && (
                <div className="mx-2 rounded-lg border border-sidebar-border/80 bg-sidebar-accent/40 p-3 text-xs text-sidebar-foreground/65 group-data-[collapsible=icon]:hidden">
                  Create a chat to start asking questions across NVIDIA annual
                  reports.
                </div>
              )}

              {!isLoading &&
                sessions.map((session) => {
                  const isActive = session.id === activeSessionId
                  const isDeleting = deletingSessionId === session.id

                  return (
                    <SidebarMenuItem key={session.id}>
                      <SidebarMenuButton
                        isActive={isActive}
                        tooltip={getSessionTitle(session)}
                        className={cn(
                          "h-11 items-start gap-2 border border-transparent",
                          isActive &&
                            "border-primary/30 bg-primary/15 text-primary hover:bg-primary/20 hover:text-primary"
                        )}
                        onClick={() => handleSelectSession(session.id)}
                      >
                        <MessageSquareIcon className="mt-0.5 size-4" />
                        <span className="grid min-w-0 flex-1 leading-tight">
                          <span className="truncate text-sm font-medium">
                            {getSessionTitle(session)}
                          </span>
                          <span className="truncate text-xs text-sidebar-foreground/55">
                            {formatSessionDate(session.updated_at)}
                          </span>
                        </span>
                      </SidebarMenuButton>

                      <SidebarMenuAction
                        showOnHover
                        className="text-sidebar-foreground/45 hover:bg-destructive/15 hover:text-destructive"
                        disabled={isDeleting}
                        onClick={(event) => {
                          event.stopPropagation()
                          onDeleteSession?.(session.id)
                        }}
                      >
                        {isDeleting ? (
                          <LoaderCircleIcon className="size-4 animate-spin" />
                        ) : (
                          <Trash2Icon className="size-4" />
                        )}
                        <span className="sr-only">Delete session</span>
                      </SidebarMenuAction>
                    </SidebarMenuItem>
                  )
                })}
            </SidebarMenu>
          </SidebarGroupContent>
        </SidebarGroup>
      </SidebarContent>

      <SidebarFooter className="border-t border-sidebar-border/80 p-3">
        <div className="flex items-center gap-2 rounded-lg border border-sidebar-border/80 bg-sidebar-accent/40 p-2 text-xs text-sidebar-foreground/70 group-data-[collapsible=icon]:justify-center group-data-[collapsible=icon]:px-0">
          <FileTextIcon className="size-4 text-primary" />
          <div className="min-w-0 group-data-[collapsible=icon]:hidden">
            <p className="truncate font-medium text-sidebar-foreground">
              NVIDIA reports
            </p>
            <p className="truncate">FY2017 to FY2026 indexed</p>
          </div>
        </div>
      </SidebarFooter>

      <SidebarRail />
    </Sidebar>
  )
}
