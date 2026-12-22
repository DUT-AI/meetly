'use client';

import {
  Archive,
  ChevronDown,
  ChevronRight,
  Circle,
  CircleCheck,
  CircleDashed,
  CircleDot,
  CircleDotDashed,
  MoreHorizontal,
  Plus,
} from 'lucide-react';
import { useMemo, useState } from 'react';

import { Button } from '@/components/ui/button';
import { ProjectAvatar } from '@/features/projects/components/project-avatar';
import { TaskActions } from '@/features/tasks/components/task-actions';
import { TaskLabels } from '@/features/tasks/components/task-labels';
import {
  TaskAssigneePicker,
  TaskDueDatePicker,
  TaskKeyBadge,
  TaskPriorityPicker,
  TaskStatusPicker,
} from '@/features/tasks/components/task-property-pickers';
import { TaskQuickAdd } from '@/features/tasks/components/task-quick-add';
import { useCreateTaskModal } from '@/features/tasks/hooks/use-create-task-modal';
import { DEFAULT_TASK_DISPLAY_PROPERTIES, type TaskDisplayProperties } from '@/features/tasks/hooks/use-task-display-properties';
import { useTaskPeek } from '@/features/tasks/hooks/use-task-peek';
import { type PopulatedTask, TaskStatus } from '@/features/tasks/types';
import { cn, snakeCaseToTitleCase } from '@/lib/utils';

const STATUS_ORDER: TaskStatus[] = [TaskStatus.BACKLOG, TaskStatus.TODO, TaskStatus.IN_PROGRESS, TaskStatus.IN_REVIEW, TaskStatus.DONE];

const STATUS_META: Record<TaskStatus, { icon: typeof Circle; iconClassName: string; badgeClassName: string }> = {
  [TaskStatus.BACKLOG]: {
    icon: CircleDashed,
    iconClassName: 'text-pink-500',
    badgeClassName: 'bg-pink-50 text-pink-700',
  },
  [TaskStatus.TODO]: {
    icon: Circle,
    iconClassName: 'text-red-500',
    badgeClassName: 'bg-red-50 text-red-700',
  },
  [TaskStatus.IN_PROGRESS]: {
    icon: CircleDotDashed,
    iconClassName: 'text-amber-500',
    badgeClassName: 'bg-amber-50 text-amber-700',
  },
  [TaskStatus.IN_REVIEW]: {
    icon: CircleDot,
    iconClassName: 'text-blue-500',
    badgeClassName: 'bg-blue-50 text-blue-700',
  },
  [TaskStatus.DONE]: {
    icon: CircleCheck,
    iconClassName: 'text-emerald-500',
    badgeClassName: 'bg-emerald-50 text-emerald-700',
  },
};

interface DataGroupedListProps {
  data: PopulatedTask[];
  workspaceId?: string;
  projectId?: string | null;
  hideProjectBadge?: boolean;
  displayProperties?: TaskDisplayProperties;
}

export const DataGroupedList = ({
  data,
  workspaceId,
  projectId,
  hideProjectBadge = false,
  displayProperties = DEFAULT_TASK_DISPLAY_PROPERTIES,
}: DataGroupedListProps) => {
  const { open: openPeek } = useTaskPeek();
  const { open: openCreateModal } = useCreateTaskModal();
  const [collapsedGroups, setCollapsedGroups] = useState<Record<string, boolean>>({});

  const grouped = useMemo(() => {
    const groups: Record<TaskStatus, PopulatedTask[]> = {
      [TaskStatus.BACKLOG]: [],
      [TaskStatus.TODO]: [],
      [TaskStatus.IN_PROGRESS]: [],
      [TaskStatus.IN_REVIEW]: [],
      [TaskStatus.DONE]: [],
    };

    data.forEach((task) => {
      if (groups[task.status]) {
        groups[task.status].push(task);
      }
    });

    STATUS_ORDER.forEach((status) => {
      groups[status].sort((a, b) => a.position - b.position);
    });

    return groups;
  }, [data]);

  const toggleGroup = (status: TaskStatus) => {
    setCollapsedGroups((prev) => ({
      ...prev,
      [status]: !prev[status],
    }));
  };

  const handleRowClick = (e: React.MouseEvent, task: PopulatedTask) => {
    const target = e.target as HTMLElement;
    if (
      target.closest('button') ||
      target.closest('a') ||
      target.closest('[role="menuitem"]') ||
      target.closest('[data-radix-collection-item]')
    ) {
      return;
    }

    const taskId = task.$id || task.id;
    const wsId = task.workspaceId || task.workspace_id || workspaceId;
    if (!taskId) return;

    if ((e.metaKey || e.ctrlKey) && wsId) {
      window.open(`/workspaces/${wsId}/tasks/${taskId}`, '_blank', 'noopener,noreferrer');
      return;
    }

    openPeek(taskId);
  };

  const handleRowAuxClick = (e: React.MouseEvent, task: PopulatedTask) => {
    if (e.button !== 1) return;
    const taskId = task.$id || task.id;
    const wsId = task.workspaceId || task.workspace_id || workspaceId;
    if (wsId && taskId) {
      e.preventDefault();
      window.open(`/workspaces/${wsId}/tasks/${taskId}`, '_blank', 'noopener,noreferrer');
    }
  };

  return (
    <div className="space-y-3">
      {STATUS_ORDER.map((status) => {
        const items = grouped[status];
        const isCollapsed = Boolean(collapsedGroups[status]);
        const meta = STATUS_META[status];
        const StatusIcon = meta.icon;

        return (
          <div key={status} className="overflow-hidden rounded-lg border border-neutral-200/80 bg-white">
            {/* Group Header */}
            <div className="flex items-center justify-between bg-neutral-50/80 px-3 py-2">
              <button type="button" onClick={() => toggleGroup(status)} className="flex cursor-pointer items-center gap-2 text-left">
                {isCollapsed ? <ChevronRight className="size-4 text-neutral-400" /> : <ChevronDown className="size-4 text-neutral-400" />}
                <StatusIcon className={cn('size-4', meta.iconClassName)} />
                <span className="text-sm font-semibold text-neutral-800">{snakeCaseToTitleCase(status)}</span>
                <span className={cn('rounded-full px-2 py-0.5 text-[11px] font-semibold', meta.badgeClassName)}>{items.length}</span>
              </button>

              <Button
                type="button"
                variant="ghost"
                size="icon"
                className="size-6 text-neutral-500 hover:text-neutral-900"
                title={`Tạo công việc mới trong ${snakeCaseToTitleCase(status)}`}
                onClick={() => openCreateModal(status)}
              >
                <Plus className="size-4" />
              </Button>
            </div>

            {/* Group Body */}
            {!isCollapsed && (
              <div className="divide-y divide-neutral-100 border-t border-neutral-100">
                {items.length === 0 ? (
                  <div className="px-4 py-3 text-xs italic text-muted-foreground">Không có công việc nào.</div>
                ) : (
                  items.map((task) => {
                    const taskId = task.$id || task.id;
                    const taskWorkspaceId = task.workspaceId || task.workspace_id || workspaceId || '';
                    const isArchived = Boolean(task.archivedAt || task.archived_at);

                    return (
                      <div
                        key={taskId}
                        onClick={(e) => handleRowClick(e, task)}
                        onAuxClick={(e) => handleRowAuxClick(e, task)}
                        className={cn(
                          'group flex cursor-pointer flex-col gap-2 px-3 py-2.5 transition hover:bg-neutral-50/90 md:flex-row md:items-center md:justify-between md:gap-3',
                          isArchived && 'bg-neutral-50/70 opacity-75',
                        )}
                      >
                        {/* Left: Status picker + Key + Title + Project + Labels */}
                        <div className="flex min-w-0 flex-1 items-center gap-2">
                          <TaskStatusPicker taskId={taskId} value={task.status} compact />

                          <TaskKeyBadge identifier={task.identifier} />

                          <span className="truncate text-sm font-medium text-neutral-900 group-hover:text-primary">{task.name}</span>

                          {isArchived && (
                            <span className="inline-flex shrink-0 items-center gap-0.5 rounded bg-amber-50 px-1.5 py-0.5 text-[10px] font-medium text-amber-700">
                              <Archive className="size-2.5" />
                              Lưu trữ
                            </span>
                          )}

                          {!hideProjectBadge && displayProperties.project && task.project && (
                            <span className="hidden shrink-0 items-center gap-1 rounded border border-neutral-200/70 bg-neutral-50 px-1.5 py-0.5 text-[11px] font-medium text-neutral-600 lg:inline-flex">
                              <ProjectAvatar
                                name={task.project.name}
                                image={task.project.imageUrl}
                                className="size-3.5"
                                fallbackClassName="text-[8px]"
                              />
                              <span className="max-w-[110px] truncate">{task.project.name}</span>
                            </span>
                          )}

                          {displayProperties.labels && task.labels && task.labels.length > 0 && (
                            <div className="hidden shrink-0 xl:flex">
                              <TaskLabels labels={task.labels} maxDisplay={2} />
                            </div>
                          )}
                        </div>

                        {/* Right: Inline editable properties + actions */}
                        <div className="flex shrink-0 items-center gap-2 pl-7 md:pl-0">
                          {displayProperties.priority && <TaskPriorityPicker taskId={taskId} value={task.priority} compact />}

                          {displayProperties.dueDate && <TaskDueDatePicker taskId={taskId} value={task.dueDate} compact />}

                          {displayProperties.assignee && taskWorkspaceId && (
                            <TaskAssigneePicker
                              taskId={taskId}
                              workspaceId={taskWorkspaceId}
                              assignees={task.assignees}
                              assigneeIds={task.assigneeIds}
                              compact
                            />
                          )}

                          <div onClick={(e) => e.stopPropagation()}>
                            <TaskActions id={taskId} projectId={task.projectId || task.project_id || ''} isArchived={isArchived}>
                              <Button
                                type="button"
                                variant="ghost"
                                size="icon"
                                className="size-7 text-neutral-400 opacity-70 hover:text-neutral-800 group-hover:opacity-100"
                              >
                                <MoreHorizontal className="size-4" />
                              </Button>
                            </TaskActions>
                          </div>
                        </div>
                      </div>
                    );
                  })
                )}

                {workspaceId && (
                  <div className="bg-neutral-50/30">
                    <TaskQuickAdd status={status} workspaceId={workspaceId} projectId={projectId} variant="list" />
                  </div>
                )}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
};
