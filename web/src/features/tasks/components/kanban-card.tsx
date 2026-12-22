'use client';

import { Archive, MoreHorizontal } from 'lucide-react';

import { ProjectAvatar } from '@/features/projects/components/project-avatar';
import { TaskLabels } from '@/features/tasks/components/task-labels';
import { TaskAssigneePicker, TaskDueDatePicker, TaskKeyBadge, TaskPriorityPicker } from '@/features/tasks/components/task-property-pickers';
import { DEFAULT_TASK_DISPLAY_PROPERTIES, type TaskDisplayProperties } from '@/features/tasks/hooks/use-task-display-properties';
import { useTaskPeek } from '@/features/tasks/hooks/use-task-peek';
import type { PopulatedTask } from '@/features/tasks/types';
import { useWorkspaceId } from '@/features/workspaces/hooks/use-workspace-id';
import { cn } from '@/lib/utils';

import { TaskActions } from './task-actions';

interface KanbanCardProps {
  task: PopulatedTask;
  displayProperties?: TaskDisplayProperties;
  hideProjectBadge?: boolean;
}

export const KanbanCard = ({ task, displayProperties = DEFAULT_TASK_DISPLAY_PROPERTIES, hideProjectBadge = false }: KanbanCardProps) => {
  const { open: openPeek } = useTaskPeek();
  const currentWorkspaceId = useWorkspaceId();

  const wsId = task.workspaceId || task.workspace_id || currentWorkspaceId || '';
  const taskId = task.$id || task.id;
  const isArchived = Boolean(task.archivedAt || task.archived_at);

  const handleClick = (e: React.MouseEvent) => {
    const target = e.target as HTMLElement;
    if (
      target.closest('button') ||
      target.closest('a') ||
      target.closest('[role="menuitem"]') ||
      target.closest('[data-radix-collection-item]')
    ) {
      return;
    }
    if (!taskId) return;

    if ((e.metaKey || e.ctrlKey) && wsId) {
      window.open(`/workspaces/${wsId}/tasks/${taskId}`, '_blank', 'noopener,noreferrer');
      return;
    }

    openPeek(taskId);
  };

  const handleAuxClick = (e: React.MouseEvent) => {
    if (e.button !== 1) return;
    if (wsId && taskId) {
      e.preventDefault();
      window.open(`/workspaces/${wsId}/tasks/${taskId}`, '_blank', 'noopener,noreferrer');
    }
  };

  return (
    <div
      onClick={handleClick}
      onAuxClick={handleAuxClick}
      className={cn(
        'group mb-2 flex cursor-pointer select-none flex-col gap-y-2 rounded-lg border border-neutral-200/80 bg-white p-3 shadow-xs transition hover:border-neutral-300 hover:shadow-md',
        isArchived && 'bg-neutral-50/80 opacity-75',
      )}
    >
      {/* Top Header: Task Key, Project Info & Actions Menu */}
      <div className="flex items-center justify-between gap-x-2">
        <div className="flex min-w-0 items-center gap-1.5">
          <TaskKeyBadge identifier={task.identifier} />
          {!hideProjectBadge && displayProperties.project && task.project && (
            <div className="flex min-w-0 items-center gap-1">
              <ProjectAvatar
                name={task.project.name}
                image={task.project.imageUrl}
                className="size-4 shrink-0"
                fallbackClassName="text-[8px]"
              />
              <span className="truncate text-xs font-medium text-neutral-500">{task.project.name}</span>
            </div>
          )}
          {isArchived && (
            <span className="inline-flex shrink-0 items-center gap-0.5 rounded bg-amber-50 px-1.5 py-0.5 text-[10px] font-medium text-amber-700">
              <Archive className="size-2.5" />
              Lưu trữ
            </span>
          )}
        </div>

        <div onClick={(e) => e.stopPropagation()}>
          <TaskActions id={taskId} projectId={task.projectId} isArchived={isArchived}>
            <button
              type="button"
              title="Tùy chọn"
              className="flex size-6 items-center justify-center rounded-md text-neutral-400 opacity-60 transition hover:bg-neutral-100 hover:text-neutral-700 group-hover:opacity-100"
            >
              <MoreHorizontal className="size-4" />
            </button>
          </TaskActions>
        </div>
      </div>

      {/* Task Name */}
      <h4 className="line-clamp-2 text-sm font-semibold leading-snug text-neutral-900 transition-colors group-hover:text-primary">
        {task.name}
      </h4>

      {/* Labels (if any) */}
      {displayProperties.labels && task.labels && task.labels.length > 0 && (
        <div className="flex flex-wrap gap-1">
          <TaskLabels labels={task.labels} maxDisplay={3} />
        </div>
      )}

      {/* Footer: Inline Priority, Due Date & Assignee Pickers */}
      {(displayProperties.priority || displayProperties.dueDate || displayProperties.assignee) && (
        <div className="flex items-center justify-between gap-1.5 border-t border-neutral-100 pt-2">
          <div className="flex flex-wrap items-center gap-1">
            {displayProperties.priority && <TaskPriorityPicker taskId={taskId} value={task.priority} compact />}

            {displayProperties.dueDate && <TaskDueDatePicker taskId={taskId} value={task.dueDate} compact />}
          </div>

          {displayProperties.assignee && wsId && (
            <TaskAssigneePicker taskId={taskId} workspaceId={wsId} assignees={task.assignees} assigneeIds={task.assigneeIds} compact />
          )}
        </div>
      )}
    </div>
  );
};
