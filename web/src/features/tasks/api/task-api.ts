import { api } from '@/lib/api';

import {
  type PopulatedTask,
  type TaskActivity,
  type TaskComment,
  TaskPriority,
  TaskStatus,
  normalizeTask,
  normalizeTaskActivity,
  normalizeTaskComment,
} from '../types';

export interface GetTasksParams {
  workspaceId: string;
  projectId?: string | null;
  assigneeId?: string | string[] | null;
  status?: TaskStatus | TaskStatus[] | null;
  priority?: TaskPriority | TaskPriority[] | null;
  labels?: string[] | null;
  search?: string | null;
  dueDate?: string | null;
  includeArchived?: boolean;
  archivedOnly?: boolean;
}

export interface CreateTaskPayload {
  name: string;
  status: TaskStatus;
  priority?: TaskPriority;
  labels?: string[];
  workspaceId: string;
  projectId: string;
  assigneeIds?: string[];
  startDate?: Date | string | null;
  dueDate?: Date | string | null;
  description?: string;
}

export interface UpdateTaskPayload {
  name?: string;
  status?: TaskStatus;
  priority?: TaskPriority;
  labels?: string[];
  projectId?: string;
  assigneeIds?: string[];
  startDate?: Date | string | null;
  dueDate?: Date | string | null;
  archived?: boolean;
  description?: string;
}

export interface BulkUpdateTaskItem {
  id?: string;
  $id?: string;
  status: TaskStatus;
  position: number;
}

function serializeCsvParam(value: string | string[] | null | undefined): string | undefined {
  if (!value) return undefined;
  if (Array.isArray(value)) {
    const cleaned = value.filter(Boolean);
    return cleaned.length > 0 ? cleaned.join(',') : undefined;
  }
  return value;
}

export const taskApi = {
  getTasks: async (params: GetTasksParams): Promise<{ documents: PopulatedTask[]; total: number }> => {
    const queryParams: Record<string, any> = {
      workspaceId: params.workspaceId,
    };
    if (params.projectId) queryParams.projectId = params.projectId;
    const assigneeParam = serializeCsvParam(params.assigneeId);
    if (assigneeParam) queryParams.assigneeId = assigneeParam;
    const statusParam = serializeCsvParam(params.status);
    if (statusParam) queryParams.status = statusParam;
    const priorityParam = serializeCsvParam(params.priority);
    if (priorityParam) queryParams.priority = priorityParam;
    const labelsParam = serializeCsvParam(params.labels);
    if (labelsParam) queryParams.labels = labelsParam;
    if (params.search) queryParams.search = params.search;
    if (params.dueDate) queryParams.dueDate = params.dueDate;
    if (params.includeArchived) queryParams.includeArchived = true;
    if (params.archivedOnly) queryParams.archivedOnly = true;

    const response = await api.get<{ data: { documents: any[]; total: number } }>('/tasks', {
      params: queryParams,
    });
    const result = response.data?.data ?? response.data;
    return {
      documents: (result.documents || []).map(normalizeTask),
      total: result.total || 0,
    };
  },

  getMyGlobalTasks: async (params?: {
    status?: TaskStatus | TaskStatus[] | null;
    priority?: TaskPriority | TaskPriority[] | null;
    labels?: string[] | null;
    search?: string | null;
    dueDate?: string | null;
    includeArchived?: boolean;
  }): Promise<{ documents: PopulatedTask[]; total: number }> => {
    const queryParams: Record<string, any> = {};
    const statusParam = serializeCsvParam(params?.status);
    if (statusParam) queryParams.status = statusParam;
    const priorityParam = serializeCsvParam(params?.priority);
    if (priorityParam) queryParams.priority = priorityParam;
    const labelsParam = serializeCsvParam(params?.labels);
    if (labelsParam) queryParams.labels = labelsParam;
    if (params?.search) queryParams.search = params.search;
    if (params?.dueDate) queryParams.dueDate = params.dueDate;
    if (params?.includeArchived) queryParams.includeArchived = true;

    const response = await api.get<{ data: { documents: any[]; total: number } }>('/tasks/my-tasks', {
      params: queryParams,
    });
    const result = response.data?.data ?? response.data;
    return {
      documents: (result.documents || []).map(normalizeTask),
      total: result.total || 0,
    };
  },

  getTask: async (taskId: string): Promise<PopulatedTask> => {
    const response = await api.get<{ data: any }>(`/tasks/${taskId}`);
    const result = response.data?.data ?? response.data;
    return normalizeTask(result);
  },

  createTask: async (payload: CreateTaskPayload): Promise<PopulatedTask> => {
    const formattedStartDate = payload.startDate
      ? payload.startDate instanceof Date
        ? payload.startDate.toISOString()
        : payload.startDate
      : null;
    const formattedDueDate = payload.dueDate ? (payload.dueDate instanceof Date ? payload.dueDate.toISOString() : payload.dueDate) : null;
    const body: Record<string, any> = {
      name: payload.name,
      status: payload.status,
      priority: payload.priority,
      labels: payload.labels,
      workspace_id: payload.workspaceId,
      project_id: payload.projectId,
      assignee_ids: payload.assigneeIds || [],
      start_date: formattedStartDate,
      due_date: formattedDueDate,
      description: payload.description,
    };
    const response = await api.post<{ data: any }>('/tasks', body);
    const result = response.data?.data ?? response.data;
    return normalizeTask(result);
  },

  updateTask: async (taskId: string, payload: UpdateTaskPayload): Promise<PopulatedTask> => {
    const body: Record<string, any> = {};
    if (payload.name !== undefined) body.name = payload.name;
    if (payload.status !== undefined) body.status = payload.status;
    if (payload.priority !== undefined) body.priority = payload.priority;
    if (payload.labels !== undefined) body.labels = payload.labels;
    if (payload.projectId !== undefined) body.project_id = payload.projectId;
    if (payload.assigneeIds !== undefined) body.assignee_ids = payload.assigneeIds;
    if (payload.startDate !== undefined) {
      body.start_date = payload.startDate
        ? payload.startDate instanceof Date
          ? payload.startDate.toISOString()
          : payload.startDate
        : null;
    }
    if (payload.dueDate !== undefined) {
      body.due_date = payload.dueDate ? (payload.dueDate instanceof Date ? payload.dueDate.toISOString() : payload.dueDate) : null;
    }
    if (payload.archived !== undefined) body.archived = payload.archived;
    if (payload.description !== undefined) body.description = payload.description;

    const response = await api.patch<{ data: any }>(`/tasks/${taskId}`, body);
    const result = response.data?.data ?? response.data;
    return normalizeTask(result);
  },

  bulkUpdateTasks: async (tasks: BulkUpdateTaskItem[]): Promise<{ updatedTasks: PopulatedTask[]; workspaceId?: string }> => {
    const mappedTasks = tasks.map((t) => ({
      id: t.id ?? t.$id,
      status: t.status,
      position: t.position,
    }));
    const response = await api.post<{ data: { updatedTasks: any[]; workspaceId?: string } }>('/tasks/bulk-update', { tasks: mappedTasks });
    const result = response.data?.data ?? response.data;
    return {
      updatedTasks: (result.updatedTasks || []).map(normalizeTask),
      workspaceId: result.workspaceId,
    };
  },

  deleteTask: async (taskId: string): Promise<{ id: string }> => {
    const response = await api.delete<{ data: { id: string } }>(`/tasks/${taskId}`);
    return response.data?.data ?? response.data;
  },

  getTaskActivities: async (taskId: string): Promise<TaskActivity[]> => {
    const response = await api.get<{ data: any[] }>(`/tasks/${taskId}/activities`);
    const result = response.data?.data ?? response.data;
    return (result || []).map(normalizeTaskActivity);
  },

  getTaskComments: async (taskId: string): Promise<TaskComment[]> => {
    const response = await api.get<{ data: any[] }>(`/tasks/${taskId}/comments`);
    const result = response.data?.data ?? response.data;
    return (result || []).map(normalizeTaskComment);
  },

  createTaskComment: async (taskId: string, data: { content: string; mentions?: string[] }): Promise<TaskComment> => {
    const response = await api.post<{ data: any }>(`/tasks/${taskId}/comments`, data);
    const result = response.data?.data ?? response.data;
    return normalizeTaskComment(result);
  },

  updateTaskComment: async (taskId: string, commentId: string, data: { content: string; mentions?: string[] }): Promise<TaskComment> => {
    const response = await api.patch<{ data: any }>(`/tasks/${taskId}/comments/${commentId}`, data);
    const result = response.data?.data ?? response.data;
    return normalizeTaskComment(result);
  },

  deleteTaskComment: async (taskId: string, commentId: string): Promise<{ id: string }> => {
    const response = await api.delete<{ data: { id: string } }>(`/tasks/${taskId}/comments/${commentId}`);
    return response.data?.data ?? response.data;
  },
};
