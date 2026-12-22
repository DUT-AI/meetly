'use client';

import { Loader2, PlusIcon } from 'lucide-react';
import { useQueryState } from 'nuqs';
import { useCallback, useEffect, useRef } from 'react';

import { DottedSeparator } from '@/components/dotted-separator';
import { Button } from '@/components/ui/button';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { useBulkUpdateTasks } from '@/features/tasks/api/use-bulk-update-tasks';
import { useGetTasks } from '@/features/tasks/api/use-get-tasks';
import { useCreateTaskModal } from '@/features/tasks/hooks/use-create-task-modal';
import { useTaskDisplayProperties } from '@/features/tasks/hooks/use-task-display-properties';
import { useTaskFilters } from '@/features/tasks/hooks/use-task-filters';
import { useTaskPeek } from '@/features/tasks/hooks/use-task-peek';
import type { TaskStatus } from '@/features/tasks/types';
import { useWorkspaceId } from '@/features/workspaces/hooks/use-workspace-id';

import { DataCalendar } from './data-calendar';
import { AppliedFilterChips, DataFilters } from './data-filters';
import { DataGroupedList } from './data-grouped-list';
import { DataKanban } from './data-kanban';
import { DataSearch } from './data-search';
import { TaskDisplayMenu } from './task-display-menu';

interface TaskViewSwitcherProps {
  projectId?: string;
  hideProjectFilter?: boolean;
}

const isEditableElement = (target: EventTarget | null): boolean => {
  if (!(target instanceof HTMLElement)) return false;
  const tag = target.tagName;
  if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return true;
  if (target.isContentEditable) return true;
  return Boolean(target.closest('[contenteditable="true"], .ProseMirror'));
};

export const TaskViewSwitcher = ({ projectId, hideProjectFilter }: TaskViewSwitcherProps) => {
  const [view, setView] = useQueryState('task-view', {
    defaultValue: 'list',
  });
  const activeView = view === 'table' ? 'list' : view;
  const [{ status, priority, assigneeId, projectId: filteredProjectId, labels, dueDate, search, includeArchived }] = useTaskFilters();

  const workspaceId = useWorkspaceId();
  const effectiveProjectId = projectId ?? filteredProjectId;
  const searchInputRef = useRef<HTMLInputElement | null>(null);

  const { open } = useCreateTaskModal();
  const { taskId: peekTaskId, close: closePeek } = useTaskPeek();
  const { displayProperties, toggleProperty, resetDisplayProperties, hiddenCount } = useTaskDisplayProperties();

  const { data: tasks, isLoading: isLoadingTasks } = useGetTasks({
    workspaceId,
    status,
    priority,
    labels,
    assigneeId,
    projectId: effectiveProjectId,
    dueDate,
    search,
    includeArchived,
  });

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.metaKey || e.ctrlKey || e.altKey) return;

      if (e.key === 'Escape') {
        if (peekTaskId && !isEditableElement(e.target)) {
          closePeek();
        }
        return;
      }

      if (isEditableElement(e.target)) return;
      if (document.querySelector('[role="dialog"]')) return;

      if (e.key === 'c' || e.key === 'C') {
        e.preventDefault();
        open();
      } else if (e.key === '/') {
        e.preventDefault();
        searchInputRef.current?.focus();
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [open, peekTaskId, closePeek]);

  const { mutate: bulkUpdateTasks } = useBulkUpdateTasks();

  const onKanbanChange = useCallback(
    (tasks: { $id: string; status: TaskStatus; position: number }[]) => {
      bulkUpdateTasks({
        json: { tasks },
      });
    },
    [bulkUpdateTasks],
  );

  const taskList = tasks?.documents ?? [];

  return (
    <Tabs value={activeView} onValueChange={setView} className="w-full flex-1 rounded-lg border bg-white">
      <div className="flex h-full flex-col overflow-auto p-4">
        {/* Plane-style compact header bar */}
        <div className="flex flex-col gap-3 xl:flex-row xl:items-center xl:justify-between">
          <TabsList className="w-full xl:w-auto">
            <TabsTrigger className="h-8 w-full xl:w-auto" value="list">
              List
            </TabsTrigger>

            <TabsTrigger className="h-8 w-full xl:w-auto" value="kanban">
              Kanban
            </TabsTrigger>

            <TabsTrigger className="h-8 w-full xl:w-auto" value="calendar">
              Calendar
            </TabsTrigger>
          </TabsList>

          <div className="flex flex-wrap items-center gap-2">
            <DataSearch inputRef={searchInputRef} />

            <DataFilters hideProjectFilter={hideProjectFilter} />

            <TaskDisplayMenu
              displayProperties={displayProperties}
              onToggle={toggleProperty}
              onReset={resetDisplayProperties}
              hiddenCount={hiddenCount}
              hideProjectOption={hideProjectFilter}
            />

            <Button onClick={() => open()} size="sm" className="h-8 gap-1.5" title="Tạo công việc mới (C)">
              <PlusIcon className="size-4" />
              <span>Tạo mới</span>
              <kbd className="ml-0.5 hidden rounded bg-white/20 px-1 py-0.2 text-[10px] font-medium sm:inline-block">C</kbd>
            </Button>
          </div>
        </div>

        {/* Applied Filter Chips row */}
        <AppliedFilterChips hideProjectFilter={hideProjectFilter} />

        <DottedSeparator className="my-4" />

        {isLoadingTasks ? (
          <div className="flex h-[200px] w-full flex-col items-center justify-center rounded-lg border">
            <Loader2 className="size-5 animate-spin text-muted-foreground" />
          </div>
        ) : (
          <>
            <TabsContent value="list" className="mt-0">
              <DataGroupedList
                data={taskList}
                workspaceId={workspaceId}
                projectId={effectiveProjectId}
                hideProjectBadge={hideProjectFilter}
                displayProperties={displayProperties}
              />
            </TabsContent>

            <TabsContent value="kanban" className="mt-0">
              <DataKanban
                data={taskList}
                onChange={onKanbanChange}
                workspaceId={workspaceId}
                projectId={effectiveProjectId}
                displayProperties={displayProperties}
                hideProjectBadge={hideProjectFilter}
              />
            </TabsContent>

            <TabsContent value="calendar" className="mt-0 h-full pb-4">
              <DataCalendar data={taskList} />
            </TabsContent>
          </>
        )}
      </div>
    </Tabs>
  );
};
