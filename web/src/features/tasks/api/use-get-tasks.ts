'use client';

import { useQuery } from '@tanstack/react-query';

import type { TaskPriority, TaskStatus } from '@/features/tasks/types';

import { taskApi } from './task-api';

interface UseGetTasksProps {
  workspaceId: string;
  projectId?: string | null;
  status?: TaskStatus | TaskStatus[] | null;
  priority?: TaskPriority | TaskPriority[] | null;
  labels?: string[] | null;
  search?: string | null;
  assigneeId?: string | string[] | null;
  dueDate?: string | null;
  includeArchived?: boolean;
  archivedOnly?: boolean;
}

export const useGetTasks = ({
  workspaceId,
  projectId,
  status,
  priority,
  labels,
  search,
  assigneeId,
  dueDate,
  includeArchived = false,
  archivedOnly = false,
}: UseGetTasksProps) => {
  const query = useQuery({
    queryKey: [
      'tasks',
      workspaceId,
      projectId ?? null,
      status ?? null,
      priority ?? null,
      labels ?? null,
      search ?? null,
      assigneeId ?? null,
      dueDate ?? null,
      includeArchived,
      archivedOnly,
    ],
    queryFn: async () => {
      return await taskApi.getTasks({
        workspaceId,
        projectId: projectId ?? null,
        status: status ?? null,
        priority: priority ?? null,
        labels: labels ?? null,
        search: search ?? null,
        assigneeId: assigneeId ?? null,
        dueDate: dueDate ?? null,
        includeArchived,
        archivedOnly,
      });
    },
    enabled: !!workspaceId,
  });

  return query;
};
