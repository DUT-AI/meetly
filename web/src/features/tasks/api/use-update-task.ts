'use client';

import { type QueryKey, useMutation, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';

import { type PopulatedTask } from '../types';
import { type UpdateTaskPayload, taskApi } from './task-api';

type RequestType = {
  json: UpdateTaskPayload;
  param: { taskId: string };
  silent?: boolean;
  optimisticAssignees?: PopulatedTask['assignees'];
};
type ResponseType = { data: PopulatedTask };

interface MutationContext {
  previousTask?: PopulatedTask;
  previousTaskLists: Array<[QueryKey, { documents: PopulatedTask[]; total: number } | undefined]>;
  previousGlobalTaskLists: Array<[QueryKey, { documents: PopulatedTask[]; total: number } | undefined]>;
}

function applyOptimisticPatch(
  task: PopulatedTask,
  json: UpdateTaskPayload,
  optimisticAssignees?: PopulatedTask['assignees'],
): PopulatedTask {
  const next: PopulatedTask = { ...task };

  if (json.name !== undefined) next.name = json.name;
  if (json.status !== undefined) next.status = json.status;
  if (json.priority !== undefined) next.priority = json.priority;
  if (json.labels !== undefined) next.labels = json.labels;
  if (json.projectId !== undefined) {
    next.projectId = json.projectId;
    next.project_id = json.projectId;
  }
  if (json.assigneeIds !== undefined) {
    next.assigneeIds = json.assigneeIds;
    next.assignee_ids = json.assigneeIds;
  }
  if (optimisticAssignees !== undefined) {
    next.assignees = optimisticAssignees;
  }
  if (json.startDate !== undefined) {
    const iso = json.startDate ? (json.startDate instanceof Date ? json.startDate.toISOString() : json.startDate) : null;
    next.startDate = iso;
    next.start_date = iso;
  }
  if (json.dueDate !== undefined) {
    const iso = json.dueDate ? (json.dueDate instanceof Date ? json.dueDate.toISOString() : json.dueDate) : '';
    next.dueDate = iso;
    next.due_date = iso;
  }
  if (json.archived !== undefined) {
    const archivedIso = json.archived ? new Date().toISOString() : null;
    next.archivedAt = archivedIso;
    next.archived_at = archivedIso;
  }
  if (json.description !== undefined) {
    next.description = json.description;
  }

  return next;
}

export const useUpdateTask = () => {
  const queryClient = useQueryClient();

  const mutation = useMutation<ResponseType, Error, RequestType, MutationContext>({
    mutationFn: async ({ json, param }) => {
      const task = await taskApi.updateTask(param.taskId, json);
      return { data: task };
    },
    onMutate: async ({ json, param, optimisticAssignees }) => {
      const { taskId } = param;

      await Promise.all([
        queryClient.cancelQueries({ queryKey: ['task', taskId], exact: true }),
        queryClient.cancelQueries({ queryKey: ['tasks'] }),
        queryClient.cancelQueries({ queryKey: ['my-global-tasks'] }),
      ]);

      const previousTask = queryClient.getQueryData<PopulatedTask>(['task', taskId]);
      const previousTaskLists = queryClient.getQueriesData<{ documents: PopulatedTask[]; total: number }>({
        queryKey: ['tasks'],
      });
      const previousGlobalTaskLists = queryClient.getQueriesData<{ documents: PopulatedTask[]; total: number }>({
        queryKey: ['my-global-tasks'],
      });

      if (previousTask) {
        queryClient.setQueryData<PopulatedTask>(['task', taskId], applyOptimisticPatch(previousTask, json, optimisticAssignees));
      }

      const patchList = (old: { documents: PopulatedTask[]; total: number } | undefined) => {
        if (!old?.documents) return old;
        let changed = false;
        const documents = old.documents.map((item) => {
          if ((item.id || item.$id) === taskId) {
            changed = true;
            return applyOptimisticPatch(item, json, optimisticAssignees);
          }
          return item;
        });
        return changed ? { ...old, documents } : old;
      };

      queryClient.setQueriesData<{ documents: PopulatedTask[]; total: number }>({ queryKey: ['tasks'] }, patchList);
      queryClient.setQueriesData<{ documents: PopulatedTask[]; total: number }>({ queryKey: ['my-global-tasks'] }, patchList);

      return { previousTask, previousTaskLists, previousGlobalTaskLists };
    },
    onSuccess: ({ data }, variables) => {
      if (!variables.silent) {
        toast.success('Đã cập nhật công việc.');
      }

      const taskId = data.id || data.$id;
      const workspaceId = data.workspaceId || data.workspace_id;
      const projectId = data.projectId || data.project_id;

      queryClient.setQueryData<PopulatedTask>(['task', taskId], data);

      queryClient.invalidateQueries({
        queryKey: ['workspace-analytics', workspaceId],
        exact: true,
      });
      if (projectId) {
        queryClient.invalidateQueries({
          queryKey: ['project-analytics', projectId],
          exact: true,
        });
      }
      queryClient.invalidateQueries({
        queryKey: ['tasks', workspaceId],
        exact: false,
      });
      queryClient.invalidateQueries({
        queryKey: ['my-global-tasks'],
        exact: false,
      });
      queryClient.invalidateQueries({
        queryKey: ['task', taskId],
        exact: true,
      });
      queryClient.invalidateQueries({
        queryKey: ['task-activities', taskId],
        exact: true,
      });
      queryClient.invalidateQueries({
        queryKey: ['notifications'],
      });
    },
    onError: (error, variables, context) => {
      console.error('[UPDATE_TASK]: ', error);
      toast.error('Không thể cập nhật công việc.');

      if (context?.previousTask) {
        queryClient.setQueryData(['task', variables.param.taskId], context.previousTask);
      }
      context?.previousTaskLists.forEach(([key, data]) => {
        queryClient.setQueryData(key, data);
      });
      context?.previousGlobalTaskLists.forEach(([key, data]) => {
        queryClient.setQueryData(key, data);
      });
    },
  });

  return mutation;
};
