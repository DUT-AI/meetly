import { parseAsArrayOf, parseAsBoolean, parseAsString, parseAsStringEnum, useQueryStates } from 'nuqs';

import { TaskPriority, TaskStatus } from '@/features/tasks/types';

export const useTaskFilters = () => {
  return useQueryStates({
    projectId: parseAsString,
    status: parseAsArrayOf(parseAsStringEnum(Object.values(TaskStatus))),
    priority: parseAsArrayOf(parseAsStringEnum(Object.values(TaskPriority))),
    assigneeId: parseAsArrayOf(parseAsString),
    labels: parseAsArrayOf(parseAsString),
    search: parseAsString,
    dueDate: parseAsString,
    includeArchived: parseAsBoolean.withDefault(false),
  });
};
