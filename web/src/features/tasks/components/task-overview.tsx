'use client';

import { format } from 'date-fns';
import { Archive, CalendarClock, Clock, FolderKanban } from 'lucide-react';
import Link from 'next/link';

import { ProjectAvatar } from '@/features/projects/components/project-avatar';
import {
  TaskAssigneePicker,
  TaskDueDatePicker,
  TaskKeyBadge,
  TaskLabelsPicker,
  TaskPriorityPicker,
  TaskStartDatePicker,
  TaskStatusPicker,
} from '@/features/tasks/components/task-property-pickers';
import type { PopulatedTask } from '@/features/tasks/types';

interface TaskOverviewProps {
  task: PopulatedTask;
}

const formatTimestamp = (value?: string | null) => {
  if (!value) return null;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return null;
  return format(date, 'dd/MM/yyyy HH:mm');
};

export const TaskOverview = ({ task }: TaskOverviewProps) => {
  const resolvedTaskId = task.id || task.$id;
  const resolvedWorkspaceId = task.workspaceId || task.workspace_id || '';
  const resolvedProjectId = task.projectId || task.project_id || task.project?.id || task.project?.$id || '';

  const createdLabel = formatTimestamp(task.$createdAt || task.created_at);
  const updatedLabel = formatTimestamp(task.$updatedAt || task.updated_at);
  const archivedLabel = formatTimestamp(task.archivedAt || task.archived_at);

  return (
    <aside className="w-full shrink-0 lg:sticky lg:top-6 lg:w-80">
      <div className="rounded-xl border border-neutral-200/80 bg-white shadow-xs">
        <div className="flex items-center justify-between border-b border-neutral-100 px-4 py-3">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-neutral-500">Thuộc tính</h2>
          <TaskKeyBadge identifier={task.identifier} />
        </div>

        <div className="space-y-3 p-4">
          <SidebarPropertyRow label="Trạng thái">
            <TaskStatusPicker taskId={resolvedTaskId} value={task.status} />
          </SidebarPropertyRow>

          <SidebarPropertyRow label="Độ ưu tiên">
            <TaskPriorityPicker taskId={resolvedTaskId} value={task.priority} />
          </SidebarPropertyRow>

          <SidebarPropertyRow label="Người thực hiện">
            <TaskAssigneePicker
              taskId={resolvedTaskId}
              workspaceId={resolvedWorkspaceId}
              assignees={task.assignees}
              assigneeIds={task.assigneeIds}
            />
          </SidebarPropertyRow>

          <SidebarPropertyRow label="Ngày bắt đầu">
            <TaskStartDatePicker taskId={resolvedTaskId} value={task.startDate} />
          </SidebarPropertyRow>

          <SidebarPropertyRow label="Hạn chót">
            <TaskDueDatePicker taskId={resolvedTaskId} value={task.dueDate} />
          </SidebarPropertyRow>

          <SidebarPropertyRow label="Nhãn" alignTop>
            <TaskLabelsPicker taskId={resolvedTaskId} workspaceId={resolvedWorkspaceId} labels={task.labels} />
          </SidebarPropertyRow>
        </div>

        <div className="space-y-2.5 border-t border-neutral-100 bg-neutral-50/50 px-4 py-3 text-xs">
          {task.project && (
            <div className="flex items-center justify-between gap-2">
              <span className="inline-flex shrink-0 items-center gap-1.5 text-muted-foreground">
                <FolderKanban className="size-3.5" />
                Dự án
              </span>
              <Link
                href={`/workspaces/${resolvedWorkspaceId}/projects/${resolvedProjectId}`}
                className="inline-flex min-w-0 items-center gap-1.5 rounded-md px-1.5 py-0.5 font-medium text-neutral-800 transition hover:bg-neutral-200/60"
              >
                <ProjectAvatar
                  name={task.project.name}
                  image={task.project.imageUrl}
                  className="size-4 shrink-0"
                  fallbackClassName="text-[8px]"
                />
                <span className="truncate">{task.project.name}</span>
              </Link>
            </div>
          )}

          {archivedLabel && (
            <div className="flex items-center justify-between gap-2 text-amber-700">
              <span className="inline-flex items-center gap-1.5">
                <Archive className="size-3.5" />
                Đã lưu trữ
              </span>
              <span className="font-medium">{archivedLabel}</span>
            </div>
          )}

          {createdLabel && (
            <div className="flex items-center justify-between gap-2 text-muted-foreground">
              <span className="inline-flex items-center gap-1.5">
                <CalendarClock className="size-3.5" />
                Ngày tạo
              </span>
              <span className="font-medium text-neutral-700">{createdLabel}</span>
            </div>
          )}

          {updatedLabel && (
            <div className="flex items-center justify-between gap-2 text-muted-foreground">
              <span className="inline-flex items-center gap-1.5">
                <Clock className="size-3.5" />
                Cập nhật
              </span>
              <span className="font-medium text-neutral-700">{updatedLabel}</span>
            </div>
          )}
        </div>
      </div>
    </aside>
  );
};

interface SidebarPropertyRowProps {
  label: string;
  alignTop?: boolean;
  children: React.ReactNode;
}

const SidebarPropertyRow = ({ label, alignTop = false, children }: SidebarPropertyRowProps) => (
  <div className={`grid grid-cols-[110px_1fr] gap-2 ${alignTop ? 'items-start' : 'items-center'}`}>
    <span className={`text-xs font-medium text-muted-foreground ${alignTop ? 'pt-1.5' : ''}`}>{label}</span>
    <div className="min-w-0">{children}</div>
  </div>
);
